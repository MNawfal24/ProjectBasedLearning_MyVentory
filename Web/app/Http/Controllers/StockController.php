<?php

namespace App\Http\Controllers;

use App\Models\Outlet;
use App\Models\Product;
use App\Models\Stock;
use App\Models\StockAlert;
use App\Models\StockMovement;
use App\Services\DashboardStats;
use App\Services\StockLedger;
use Carbon\CarbonImmutable;
use Illuminate\Http\Request;
use Illuminate\Http\JsonResponse;
use Illuminate\Support\Collection;
use Illuminate\Support\Facades\DB;
use Illuminate\Validation\ValidationException;
use Inertia\Inertia;
use Inertia\Response;

class StockController extends Controller
{
    public function latestAlert(): JsonResponse
    {
        return response()->json([
            'latest_id' => StockAlert::query()->max('id') ?? 0,
        ]);
    }

    public function alerts(Request $request): JsonResponse
    {
        $data = $request->validate([
            'after' => ['required', 'integer', 'min:0'],
        ]);

        $alerts = StockAlert::query()
            ->with(['outlet:id,code,name', 'product:id,name,unit'])
            ->where('id', '>', $data['after'])
            ->orderBy('id')
            ->limit(20)
            ->get()
            ->map(fn (StockAlert $alert) => [
                'id' => $alert->id,
                'outlet' => $alert->outlet->name,
                'product' => $alert->product->name,
                'quantity' => (float) $alert->quantity,
                'min_quantity' => (float) $alert->min_quantity,
                'unit' => $alert->product->unit,
            ]);

        return response()->json(['data' => $alerts]);
    }

    public function index(Request $request, DashboardStats $stats): Response
    {
        $outletId = $request->integer('outlet') ?: null;
        $status = $request->string('status')->toString();

        $query = Stock::query()->with(['outlet:id,code', 'product:id,name,unit,sku']);

        if ($outletId) {
            $query->where('outlet_id', $outletId);
        }

        if ($status === 'low') {
            $query->whereColumn('quantity', '<=', 'min_quantity')->where('quantity', '>', 0);
        } elseif ($status === 'out') {
            $query->where('quantity', '<=', 0);
        }

        // Most recently changed rows first so stock updates (from the mobile app
        // or the web) surface at the top of the list.
        $rows = $query->orderByDesc('updated_at')->orderByDesc('id')->paginate(25)->withQueryString();

        // Aggregates come from the outlet scope only: a chart limited to one status
        // would show a single bar and say nothing.
        $overview = $this->overview(
            Stock::query()
                ->with('outlet:id,code')
                ->when($outletId, fn ($builder) => $builder->where('outlet_id', $outletId))
                ->get(),
        );

        return Inertia::render('Stock/Index', [
            'stocks' => $rows->through(fn (Stock $stock) => [
                'id' => $stock->id,
                'outlet_id' => $stock->outlet_id,
                'product_id' => $stock->product_id,
                'outlet' => $stock->outlet->code,
                'product' => $stock->product->name,
                'sku' => $stock->product->sku,
                'unit' => $stock->product->unit,
                'quantity' => (float) $stock->quantity,
                'min_quantity' => (float) $stock->min_quantity,
                'updated_at' => $stock->updated_at?->toIso8601String(),
            ]),
            'movements' => StockMovement::query()
                ->with(['outlet:id,code', 'product:id,name,unit'])
                ->latest('occurred_at')
                ->limit(12)
                ->get()
                ->map(fn (StockMovement $movement) => [
                    'id' => $movement->id,
                    'outlet' => $movement->outlet->code,
                    'product' => $movement->product->name,
                    'unit' => $movement->product->unit,
                    'type' => $movement->type,
                    'quantity' => (float) $movement->quantity,
                    'note' => $movement->note,
                    'occurred_at' => $movement->occurred_at->toIso8601String(),
                ]),
            'filters' => [
                'outlet' => $outletId,
                'status' => $status,
            ],
            'outlets' => Outlet::query()->orderBy('code')->get(['id', 'code']),
            // The balance is a snapshot of the newest recorded movement, not a live count.
            'as_of' => $stats->stockAsOf($outletId),
            'products' => Product::query()->where('is_active', true)->orderBy('name')->get(['id', 'name', 'sku', 'unit']),
            'summary' => $overview['summary'],
            'chart' => ['status' => $overview['status']],
        ]);
    }

    /**
     * Status counts and unit totals for the current outlet scope. Grouped in PHP so
     * the result is identical on sqlite and postgres.
     *
     * @param  Collection<int, Stock>  $stocks
     */
    private function overview(Collection $stocks): array
    {
        $status = [];
        $summary = ['series' => 0, 'safe' => 0, 'low' => 0, 'out' => 0, 'units' => 0.0];

        foreach ($stocks as $stock) {
            $quantity = (float) $stock->quantity;
            $bucket = $quantity <= 0 ? 'out' : ($quantity <= (float) $stock->min_quantity ? 'low' : 'safe');
            $code = $stock->outlet->code;

            $status[$code] ??= ['outlet' => $code, 'safe' => 0, 'low' => 0, 'out' => 0];
            $status[$code][$bucket]++;

            $summary['series']++;
            $summary[$bucket]++;
            $summary['units'] += $quantity;
        }

        ksort($status);

        $summary['units'] = round($summary['units'], 2);

        return [
            'status' => array_values($status),
            'summary' => $summary,
        ];
    }

    public function store(Request $request, StockLedger $ledger)
    {
        $data = $request->validate([
            'outlet_id' => ['required', 'exists:outlets,id'],
            'product_id' => ['required', 'exists:products,id'],
            'type' => ['required', 'in:in,out,adjustment'],
            'quantity' => ['required', 'numeric', 'min:0', 'max:1000000'],
            'note' => ['nullable', 'string', 'max:255'],
            'occurred_at' => ['nullable', 'date'],
        ]);

        $outlet = Outlet::query()->findOrFail($data['outlet_id']);
        $product = Product::query()->findOrFail($data['product_id']);
        $occurredAt = isset($data['occurred_at']) ? CarbonImmutable::parse($data['occurred_at']) : null;

        if ($data['type'] === 'adjustment') {
            $current = (float) StockMovement::query()
                ->where('outlet_id', $outlet->id)
                ->where('product_id', $product->id)
                ->sum('quantity');
            $delta = (float) $data['quantity'] - $current;
            if (abs($delta) < 0.005) {
                throw ValidationException::withMessages(['quantity' => 'Jumlah tersebut sama dengan saldo saat ini.']);
            }
            $ledger->record($outlet, $product, 'adjustment', $delta, 'stock-opname', $data['note'] ?? null, $occurredAt);
        } else {
            if ((float) $data['quantity'] <= 0) {
                throw ValidationException::withMessages(['quantity' => 'Jumlah harus lebih dari nol.']);
            }
            $ledger->record($outlet, $product, $data['type'], (float) $data['quantity'], null, $data['note'] ?? null, $occurredAt);
        }

        return back()->with('success', 'Pergerakan stok tercatat.');
    }

    public function update(Request $request, Stock $stock, StockLedger $ledger)
    {
        $data = $request->validate([
            'min_quantity' => ['required', 'numeric', 'min:0', 'max:1000000'],
        ]);

        $ledger->setMinimum($stock->outlet, $stock->product, (float) $data['min_quantity']);

        return back()->with('success', 'Batas minimum stok diperbarui.');
    }

    /**
     * Rebuilds the cached balance of every row from its movements. Useful after a
     * manual database edit, and it is what the test suite asserts against.
     */
    public function rebuild()
    {
        $balances = StockMovement::query()
            ->select('outlet_id', 'product_id', DB::raw('SUM(quantity) as balance'))
            ->groupBy('outlet_id', 'product_id')
            ->get();

        foreach ($balances as $balance) {
            Stock::query()
                ->where('outlet_id', $balance->outlet_id)
                ->where('product_id', $balance->product_id)
                ->update(['quantity' => $balance->balance]);
        }

        return back()->with('success', 'Saldo stok dihitung ulang.');
    }
}
