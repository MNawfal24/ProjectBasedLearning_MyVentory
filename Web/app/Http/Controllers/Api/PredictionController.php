<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Models\Outlet;
use App\Models\Product;
use App\Models\Stock;
use App\Services\MlClient;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Validation\Rule;
use RuntimeException;

class PredictionController extends Controller
{
    public function salesForecast(Request $request, MlClient $ml): JsonResponse
    {
        $data = $request->validate([
            // Kosong = agregat seluruh outlet (sama dengan dashboard web).
            'outlet_id' => ['nullable', 'integer', Rule::exists('outlets', 'id')],
            'horizon_days' => ['nullable', 'integer', 'between:1,14'],
        ]);

        $outlet = isset($data['outlet_id']) ? Outlet::query()->findOrFail($data['outlet_id']) : null;

        return $this->forward($ml, '/sales-forecast', [
            'outlet' => $outlet?->code,
            'horizon_days' => (int) ($data['horizon_days'] ?? 7),
        ]);
    }

    public function demandForecast(Request $request, MlClient $ml): JsonResponse
    {
        $data = $request->validate([
            // Model demand memprediksi total semua outlet per produk; outlet opsional.
            'outlet_id' => ['nullable', 'integer', Rule::exists('outlets', 'id')],
            'product_id' => ['required', 'integer', Rule::exists('products', 'id')],
            'horizon_days' => ['nullable', 'integer', 'between:1,14'],
        ]);

        $outlet = isset($data['outlet_id']) ? Outlet::query()->findOrFail($data['outlet_id']) : null;
        $product = Product::query()->findOrFail($data['product_id']);

        return $this->forward($ml, '/demand-forecast', [
            'outlet' => $outlet?->code,
            'product' => $product->name,
            'horizon_days' => (int) ($data['horizon_days'] ?? 7),
        ]);
    }

    private function forward(MlClient $ml, string $endpoint, array $payload): JsonResponse
    {
        try {
            $response = $ml->post($endpoint, $payload);
        } catch (RuntimeException $e) {
            return response()->json(['message' => $e->getMessage()], 503);
        }

        if ($response->failed()) {
            return response()->json([
                'message' => $response->json('error.message') ?? 'Layanan prediksi menolak permintaan.',
                'details' => $response->json('error.details'),
            ], $response->status() === 422 ? 422 : 503);
        }

        return response()->json(['data' => $response->json()]);
    }
}
