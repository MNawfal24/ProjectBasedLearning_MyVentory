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

    public function test_mobile_stock_out_creates_a_web_alert_at_the_minimum_threshold(): void
    {
        $outlet = Outlet::create(['code' => 'SHOP001', 'name' => 'Toko Utama']);
        $product = Product::create([
            'sku' => 'P001',
            'name' => 'Kopi',
            'unit' => 'pcs',
            'sell_price' => 10000,
        ]);
        $ledger = app(StockLedger::class);
        $ledger->record($outlet, $product, 'in', 8);
        $ledger->setMinimum($outlet, $product, 5);

        Sanctum::actingAs(User::factory()->create(), ['read', 'write']);
        $this->postJson('/api/v1/stocks/movements', [
            'outlet_id' => $outlet->id,
            'product_id' => $product->id,
            'type' => 'out',
            'quantity' => 4,
        ])->assertCreated();

        $this->assertDatabaseHas('stock_alerts', [
            'outlet_id' => $outlet->id,
            'product_id' => $product->id,
            'quantity' => '4.00',
            'min_quantity' => '5.00',
        ]);

        $admin = User::factory()->admin()->create();
        $this->actingAs($admin, 'web');

        $this->getJson('/stock/alerts/latest')
            ->assertOk()
            ->assertJsonPath('latest_id', 1);
        $this->getJson('/stock/alerts?after=0')
            ->assertOk()
            ->assertJsonPath('data.0.product', 'Kopi')
            ->assertJsonPath('data.0.quantity', 4)
            ->assertJsonPath('data.0.min_quantity', 5);
    }

    public function test_no_web_alert_is_created_without_crossing_the_minimum(): void
    {
        $outlet = Outlet::create(['code' => 'SHOP001', 'name' => 'Toko Utama']);
        $product = Product::create([
            'sku' => 'P001',
            'name' => 'Kopi',
            'unit' => 'pcs',
            'sell_price' => 10000,
        ]);
        $ledger = app(StockLedger::class);
        $ledger->record($outlet, $product, 'in', 8);
        $ledger->setMinimum($outlet, $product, 5);
        $ledger->record($outlet, $product, 'out', 2);

        $this->assertDatabaseCount('stock_alerts', 0);
    }
}
