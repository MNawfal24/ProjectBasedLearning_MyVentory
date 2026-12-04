import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:myventory/data/inventory_store.dart';
import 'package:myventory/features/product/domain/entities/product.dart';
import 'package:myventory/widgets/outlet_product_picker.dart';

Product _product({required int stock, required String outletId}) => Product(
      id: '1',
      name: 'Chamomile',
      category: 'Tea',
      stock: stock,
      minStock: 3,
      unit: 'Box',
      buyPrice: 0,
      sellPrice: 0,
      outletId: outletId,
    );

class _PickerStore extends InventoryStore {
  @override
  List<OutletInfo> get outlets => const [
        OutletInfo(id: '1', code: 'SHOP001', name: 'Outlet Satu'),
        OutletInfo(id: '3', code: 'SHOP003', name: 'Outlet Tiga'),
      ];

  @override
  Future<Product?> fetchProduct(String id, {String? outletId}) async {
    if (outletId == '3') return _product(stock: 0, outletId: '3');
    return _product(stock: 9, outletId: '1');
  }
}

void main() {
  testWidgets(
      'menampilkan stok tiap outlet dan mengembalikan outlet yang dipilih',
      (tester) async {
    Product? picked;
    final store = _PickerStore();

    await tester.pumpWidget(
      MaterialApp(
        home: Builder(
          builder: (context) => Scaffold(
            body: Center(
              child: ElevatedButton(
                onPressed: () async {
                  picked = await showOutletProductPicker(
                    context: context,
                    store: store,
                    product: _product(stock: 9, outletId: '1'),
                  );
                },
                child: const Text('buka'),
              ),
            ),
          ),
        ),
      ),
    );

    await tester.tap(find.text('buka'));
    await tester.pumpAndSettle();

    expect(find.text('Lihat detail dari outlet mana?'), findsOneWidget);
    expect(find.text('SHOP001'), findsOneWidget);
    expect(find.text('SHOP003'), findsOneWidget);
    expect(find.text('9 Box'), findsOneWidget);
    expect(find.text('Habis'), findsOneWidget);

    await tester.tap(find.text('SHOP003'));
    await tester.pumpAndSettle();

    expect(picked, isNotNull);
    expect(picked!.outletId, '3');
    expect(picked!.stock, 0);
  });
}
