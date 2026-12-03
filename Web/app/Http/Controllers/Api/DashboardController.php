<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Http\Resources\Api\OutletResource;
use App\Models\Outlet;
use App\Services\DashboardStats;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

class DashboardController extends Controller
{
    public function summary(Request $request, DashboardStats $stats): JsonResponse
    {
        $days = $request->integer('days', 30);
        $days = in_array($days, DashboardStats::PERIODS, true) ? $days : 30;
        // Samakan cakupan dengan endpoint produk: bila outlet tidak diminta,
        // pakai outlet default (pertama) supaya angka low stock/stok konsisten.
        $outletId = $request->integer('outlet_id') ?: Outlet::query()->orderBy('id')->value('id');

        return response()->json([
            'stats' => $stats->build($days, $outletId),
            'filters' => [
                'days' => $days,
                'outlet_id' => $outletId,
            ],
            'outlets' => OutletResource::collection(
                Outlet::query()->orderBy('code')->get(['id', 'code', 'name', 'city'])
            ),
        ]);
    }
}
