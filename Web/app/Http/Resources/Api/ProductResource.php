<?php

namespace App\Http\Resources\Api;

use App\Models\Outlet;
use App\Models\Stock;
use App\Services\StockLedger;
use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\JsonResource;

class ProductResource extends JsonResource
{
    public function toArray(Request $request): array
    {
        // outlet_id=all: stok & minimum adalah jumlah seluruh outlet.
        $aggregate = $request->query('outlet_id') === 'all' && $this->relationLoaded('stocks');

        /** @var Stock|null $stock */
        $stock = ! $aggregate && $this->relationLoaded('stocks') ? $this->stocks->first() : null;

        if (! $aggregate && ! $stock) {
            $outletId = (int) ($request->integer('outlet_id') ?: Outlet::query()->orderBy('id')->value('id'));
            $outlet = Outlet::query()->find($outletId);
            if ($outlet) {
                $stock = app(StockLedger::class)->stockRow($outlet, $this->resource);
            }
        }

        return [
            'id' => $this->id,
            'sku' => $this->sku,
            'name' => $this->name,
            'category' => $this->category,
            'unit' => $this->unit,
            'sell_price' => (float) $this->sell_price,
            'buy_price' => (float) $this->buy_price,
            'supplier_name' => $this->supplier_name,
            'supplier_phone' => $this->supplier_phone,
            'is_active' => (bool) $this->is_active,
            'sold_quantity' => (int) ($this->sold_quantity ?? 0),
            'outlet_id' => $aggregate ? null : $stock?->outlet_id,
            'stock_id' => $aggregate ? null : $stock?->id,
            'stock' => $aggregate
                ? (float) $this->stocks->sum('quantity')
                : ($stock ? (float) $stock->quantity : 0.0),
            'min_stock' => $aggregate
                ? (float) $this->stocks->sum('min_quantity')
                : ($stock ? (float) $stock->min_quantity : 0.0),
            'created_at' => $this->created_at?->toIso8601String(),
            'updated_at' => $this->updated_at?->toIso8601String(),
        ];
    }
}