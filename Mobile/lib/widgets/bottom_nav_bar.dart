import 'package:flutter/material.dart';

import 'app_theme.dart';

class AppBottomNavBar extends StatelessWidget {
  final int currentIndex;
  final ValueChanged<int> onChanged;

  const AppBottomNavBar({
    super.key,
    required this.currentIndex,
    required this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.only(bottom: 6),
      decoration: BoxDecoration(
        color: context.appSurface,
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.04),
            blurRadius: 12,
            offset: const Offset(0, -3),
          ),
        ],
      ),
      child: NavigationBar(
        selectedIndex: currentIndex,
        onDestinationSelected: onChanged,
        backgroundColor: context.appSurface,
        indicatorColor: AppTheme.primary.withValues(alpha: 0.14),
        surfaceTintColor: AppTheme.primary,
        shadowColor: Colors.transparent,
        elevation: 0,
        labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
        destinations: [
          NavigationDestination(
            icon:
                Icon(Icons.dashboard_outlined, color: context.appTextSecondary),
            selectedIcon: const Icon(Icons.dashboard, color: AppTheme.primary),
            label: 'Dashboard',
          ),
          NavigationDestination(
            icon: Icon(Icons.inventory_2_outlined,
                color: context.appTextSecondary),
            selectedIcon:
                const Icon(Icons.inventory_2, color: AppTheme.primary),
            label: 'Products',
          ),
          NavigationDestination(
            icon:
                Icon(Icons.insights_outlined, color: context.appTextSecondary),
            selectedIcon: const Icon(Icons.insights, color: AppTheme.primary),
            label: 'Prediction',
          ),
          NavigationDestination(
            icon: Icon(Icons.person_outline, color: context.appTextSecondary),
            selectedIcon: const Icon(Icons.person, color: AppTheme.primary),
            label: 'Profile',
          ),
        ],
      ),
    );
  }
}
