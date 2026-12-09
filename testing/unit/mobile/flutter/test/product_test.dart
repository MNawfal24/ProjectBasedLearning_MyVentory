// Unit test: entitas Product (Mobile/lib/features/product/domain/entities/product.dart).
import 'package:flutter_test/flutter_test.dart';
import 'package:myventory/features/product/domain/entities/product.dart';

Product _product({int stock = 10, int minStock = 5, String? name, String? phone}) => Product(
      id: '1',
      name: 'Kopi Uji',
      category: 'QA',
      stock: stock,
      minStock: minStock,
      unit: 'pcs',
      buyPrice: 7000,
      sellPrice: 10000,
      supplierName: name,
      supplierPhone: phone,
    );

void main() {
  group('Product.isLowStock', () {
    for (final c in const [
      [3, 5, true],
      [5, 5, true],
      [6, 5, false],
      [0, 5, true],
      [0, 0, true],
      [1, 0, false],
    ]) {
      test('[AUTO-UNIT-MOB-006] stok ${c[0]} minimum ${c[1]} => menipis=${c[2]}', () {
        expect(_product(stock: c[0] as int, minStock: c[1] as int).isLowStock, c[2]);
      });
    }
  });

  group('Supplier', () {
    test('[AUTO-UNIT-MOB-007] hasSupplier benar bila nama atau telepon terisi (spasi diabaikan)', () {
      expect(_product().hasSupplier, isFalse);
      expect(_product(name: '   ').hasSupplier, isFalse);
      expect(_product(name: 'PT Uji').hasSupplier, isTrue);
      expect(_product(phone: '0812').hasSupplier, isTrue);
    });

    test('[AUTO-UNIT-MOB-008] nomor WhatsApp dinormalisasi ke format 62', () {
      expect(_product(phone: '0812-3456-7890').supplierWhatsappNumber, '6281234567890');
      expect(_product(phone: '+62 812 3456 7890').supplierWhatsappNumber, '6281234567890');
      expect(_product(phone: '81234567890').supplierWhatsappNumber, '6281234567890');
      expect(_product(phone: '0812-3456-7890').supplierWhatsappUri.toString(), 'https://wa.me/6281234567890');
    });

    test('[AUTO-UNIT-MOB-009] nomor kosong, terlalu pendek, atau terlalu panjang ditolak', () {
      expect(_product().supplierWhatsappNumber, isNull);
      expect(_product(phone: '0812').supplierWhatsappNumber, isNull);
      expect(_product(phone: '1234567890123456').supplierWhatsappNumber, isNull);
      expect(_product(phone: 'abc').supplierWhatsappUri, isNull);
    });
  });
}
