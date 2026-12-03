<?php

namespace Tests\Feature;

use App\Models\Outlet;
use App\Models\Product;
use App\Models\PushDevice;
use App\Models\User;
use App\Services\FcmMessageSender;
use App\Services\StockLedger;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Laravel\Sanctum\Sanctum;
use Mockery;
use Tests\TestCase;

class PushNotificationTest extends TestCase
{
    use RefreshDatabase;

    public function test_mobile_can_register_and_unregister_a_push_device(): void
    {
        Sanctum::actingAs(User::factory()->create());

        $this->postJson('/api/v1/push-devices', [
            'token' => 'fcm-device-token',
            'low_stock_threshold' => 12,
        ])->assertOk();

        $this->assertDatabaseHas('push_devices', [
            'token' => 'fcm-device-token',
            'low_stock_threshold' => '12.00',
        ]);

        $this->deleteJson('/api/v1/push-devices', [
            'token' => 'fcm-device-token',
        ])->assertOk();

        $this->assertDatabaseMissing('push_devices', ['token' => 'fcm-device-token']);
    }

    public function test_push_is_sent_once_when_stock_crosses_the_device_threshold(): void
    {
        PushDevice::create([
            'user_id' => User::factory()->create()->id,
            'token' => 'fcm-device-token',
            'low_stock_threshold' => 10,
        ]);

        $sender = Mockery::mock(FcmMessageSender::class);
        $sender->shouldReceive('send')
            ->once()
            ->withArgs(fn (string $token, string $title, string $body, array $data) =>
                $token === 'fcm-device-token'
                && $title === 'Stok menipis: Kopi'
                && str_contains($body, 'tersisa 10 pcs')
                && $data['type'] === 'low_stock')
            ->andReturn(true);
        $this->app->instance(FcmMessageSender::class, $sender);

        $outlet = Outlet::create(['code' => 'SHOP001', 'name' => 'Toko Utama']);
        $product = Product::create([
            'sku' => 'P001',
            'name' => 'Kopi',
            'unit' => 'pcs',
            'sell_price' => 10000,
        ]);
        $ledger = app(StockLedger::class);

        $ledger->record($outlet, $product, 'in', 11);
        $ledger->record($outlet, $product, 'out', 1);
        $ledger->record($outlet, $product, 'out', 1);
    }

    public function test_push_is_sent_when_minimum_stock_is_raised_above_the_current_balance(): void
    {
        PushDevice::create([
            'user_id' => User::factory()->create()->id,
            'token' => 'fcm-device-token',
            'low_stock_threshold' => 5,
        ]);

        $sender = Mockery::mock(FcmMessageSender::class);
        $sender->shouldReceive('send')->once()->andReturn(true);
        $this->app->instance(FcmMessageSender::class, $sender);

        $outlet = Outlet::create(['code' => 'SHOP001', 'name' => 'Toko Utama']);
        $product = Product::create([
            'sku' => 'P001',
            'name' => 'Kopi',
            'unit' => 'pcs',
            'sell_price' => 10000,
        ]);
        $ledger = app(StockLedger::class);
        $ledger->record($outlet, $product, 'in', 8);

        $ledger->setMinimum($outlet, $product, 10);
    }
}
