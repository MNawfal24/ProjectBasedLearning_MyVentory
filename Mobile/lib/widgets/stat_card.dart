import 'package:material_ui/material_ui.dart';

import 'app_theme.dart';

/// Kartu KPI ringkas. [delta] hanya diisi bila server mengirim perubahan periode
/// (change_pct), sehingga tidak ada angka pembanding yang dikarang di klien.
class StatCard extends StatelessWidget {
  final String title;
  final String value;
  final String subtitle;
  final IconData icon;
  final Color color;
  final String? delta;
  final bool deltaPositive;
  final bool filled;

  const StatCard({
    super.key,
    required this.title,
    required this.value,
    required this.subtitle,
    required this.icon,
    required this.color,
    this.delta,
    this.deltaPositive = true,
    this.filled = false,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: filled ? context.appBlueTint : context.appSurface,
        borderRadius: BorderRadius.circular(AppTheme.radius),
        border: Border.all(
          color: filled
              ? context.appBlueSoft
              : context.appBorder.withValues(alpha: 0.4),
        ),
        boxShadow: filled
            ? null
            : [
                BoxShadow(
                  color: AppTheme.primary.withValues(alpha: 0.05),
                  blurRadius: 10,
                  offset: const Offset(0, 2),
                ),
              ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  title,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    letterSpacing: 0.2,
                    color: filled ? AppTheme.primary : context.appTextSecondary,
                  ),
                ),
              ),
              Icon(icon, size: 18, color: color),
            ],
          ),
          const Spacer(),
          FittedBox(
            fit: BoxFit.scaleDown,
            alignment: Alignment.centerLeft,
            child: Text(
              value,
              maxLines: 1,
              style: TextStyle(
                fontSize: 20,
                height: 1.25,
                fontWeight: FontWeight.w800,
                letterSpacing: -0.2,
                color: context.appTextPrimary,
                fontFeatures: const [FontFeature.tabularFigures()],
              ),
            ),
          ),
          const SizedBox(height: 2),
          Text(
            delta ?? subtitle,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontSize: 11,
              fontWeight: FontWeight.w600,
              color: delta == null
                  ? color
                  : (deltaPositive ? AppTheme.success : AppTheme.danger),
              fontFeatures: const [FontFeature.tabularFigures()],
            ),
          ),
        ],
      ),
    );
  }
}
