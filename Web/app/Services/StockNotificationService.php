<?php

namespace App\Services;

use App\Models\PushDevice;
use App\Models\Stock;

class StockNotificationService
{
    public function __construct(private readonly FcmMessageSender $sender) {}

    public function notifyThresholdCrossings(
        Stock $stock,
        float $previousQuantity,
        float $previousMinimum,
    ): void {
        $devices = PushDevice::query()->get();
        if ($devices->isEmpty()) {
            return;
        }

        $stock->loadMissing(['product:id,name,unit', 'outlet:id,name']);

        foreach ($devices as $device) {
            $previousThreshold = max($previousMinimum, (float) $device->low_stock_threshold);
            $currentThreshold = max((float) $stock->min_quantity, (float) $device->low_stock_threshold);
            $currentQuantity = (float) $stock->quantity;

            if ($previousQuantity <= $previousThreshold || $currentQuantity > $currentThreshold) {
                continue;
            }

            $product = $stock->product;
            $outlet = $stock->outlet;
            $quantity = $this->formatQuantity($currentQuantity);
            $threshold = $this->formatQuantity($currentThreshold);
            $this->sender->send(
                $device->token,
                "Stok menipis: {$product->name}",
                "{$outlet->name}: tersisa {$quantity} {$product->unit} (batas {$threshold}).",
                [
                    'type' => 'low_stock',
                    'product_id' => (string) $product->id,
                    'stock_id' => (string) $stock->id,
                ],
            );
        }
    }

    private function formatQuantity(float $quantity): string
    {
        return rtrim(rtrim(number_format($quantity, 2, '.', ''), '0'), '.');
    }
}
