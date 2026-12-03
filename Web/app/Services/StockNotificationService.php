<?php

namespace App\Services;

use App\Models\PushDevice;
use App\Models\Stock;
use App\Models\StockAlert;
use Illuminate\Support\Facades\Log;
use Throwable;

class StockNotificationService
{
    public function __construct(private readonly FcmMessageSender $sender) {}

    public function notifyThresholdCrossings(
        Stock $stock,
        float $previousQuantity,
        float $previousMinimum,
    ): void {
        $devices = PushDevice::query()->get();
        $currentQuantity = (float) $stock->quantity;
        $currentMinimum = (float) $stock->min_quantity;
        $crossedMinimum = $previousQuantity > $previousMinimum
            && $currentQuantity <= $currentMinimum;

        if ($crossedMinimum || $devices->isNotEmpty()) {
            $stock->loadMissing(['product:id,name,unit', 'outlet:id,name']);
        }

        if ($crossedMinimum) {
            try {
                StockAlert::query()->create([
                    'outlet_id' => $stock->outlet_id,
                    'product_id' => $stock->product_id,
                    'quantity' => $currentQuantity,
                    'min_quantity' => $currentMinimum,
                ]);
            } catch (Throwable $exception) {
                Log::error('Could not persist a stock threshold alert.', [
                    'stock_id' => $stock->id,
                    'exception' => $exception::class,
                ]);
            }
        }

        foreach ($devices as $device) {
            $previousThreshold = max($previousMinimum, (float) $device->low_stock_threshold);
            $currentThreshold = max((float) $stock->min_quantity, (float) $device->low_stock_threshold);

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
