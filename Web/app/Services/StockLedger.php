<?php

namespace App\Services;

use App\Models\Outlet;
use App\Models\Product;
use App\Models\Stock;
use App\Models\StockMovement;
use Carbon\CarbonInterface;

/**
 * Single place where stock balances change. Every write appends a movement and
 * rebuilds the cached balance on `stocks`, so the two never disagree.
 */
class StockLedger
{
    public function record(
        Outlet $outlet,
        Product $product,
        string $type,
        float $quantity,
        ?string $reference = null,
        ?string $note = null,
        ?CarbonInterface $occurredAt = null,
    ): StockMovement {
        $stockBefore = $this->stockRow($outlet, $product);
        $previousQuantity = (float) $stockBefore->quantity;
        $previousMinimum = (float) $stockBefore->min_quantity;

        $movement = StockMovement::create([
            'outlet_id' => $outlet->id,
            'product_id' => $product->id,
            'type' => $type,
            'quantity' => $this->signed($type, $quantity),
            'reference' => $reference,
            'note' => $note,
            'occurred_at' => $occurredAt ?? now(),
        ]);

        $stock = $this->refreshBalance($outlet, $product);
        app(StockNotificationService::class)->notifyThresholdCrossings(
            $stock,
            $previousQuantity,
            $previousMinimum,
        );

        return $movement;
    }

    public function setMinimum(Outlet $outlet, Product $product, float $minimum): Stock
    {
        $stock = $this->stockRow($outlet, $product);
        $previousQuantity = (float) $stock->quantity;
        $previousMinimum = (float) $stock->min_quantity;
        $stock->update(['min_quantity' => $minimum]);
        $stock->refresh();

        app(StockNotificationService::class)->notifyThresholdCrossings(
            $stock,
            $previousQuantity,
            $previousMinimum,
        );

        return $stock;
    }

    public function refreshBalance(Outlet $outlet, Product $product): Stock
    {
        $stock = $this->stockRow($outlet, $product);
        $balance = (float) (StockMovement::query()
            ->where('outlet_id', $outlet->id)
            ->where('product_id', $product->id)
            ->sum('quantity') ?? 0);

        $stock->update(['quantity' => $balance]);

        return $stock;
    }

    public function stockRow(Outlet $outlet, Product $product): Stock
    {
        return Stock::firstOrCreate(
            ['outlet_id' => $outlet->id, 'product_id' => $product->id],
            ['quantity' => 0, 'min_quantity' => 0],
        );
    }

    private function signed(string $type, float $quantity): float
    {
        if (in_array($type, ['out', 'sale'], true)) {
            return -abs($quantity);
        }
        if ($type === 'in') {
            return abs($quantity);
        }
        return $quantity;
    }
}
