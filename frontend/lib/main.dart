import 'package:flutter/material.dart';

import 'screens/home_screen.dart';
import 'services/cbir_api_client.dart';
import 'theme/app_theme.dart';

void main() {
  runApp(const CbirApp());
}

class CbirApp extends StatefulWidget {
  const CbirApp({
    super.key,
    this.apiClient,
    this.autoLoadOnInit = true,
    this.initialThemeMode = ThemeMode.dark,
  });

  final CbirApiClient? apiClient;
  final bool autoLoadOnInit;
  final ThemeMode initialThemeMode;

  @override
  State<CbirApp> createState() => _CbirAppState();
}

class _CbirAppState extends State<CbirApp> {
  late ThemeMode _themeMode;

  @override
  void initState() {
    super.initState();
    _themeMode = widget.initialThemeMode;
  }

  void _toggleTheme() {
    setState(() {
      _themeMode =
          _themeMode == ThemeMode.dark ? ThemeMode.light : ThemeMode.dark;
    });
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'OpticLab CBIR — TAD0018 / PDI',
      debugShowCheckedModeBanner: false,
      themeMode: _themeMode,
      theme: AppTheme.light(),
      darkTheme: AppTheme.dark(),
      home: HomeScreen(
        apiClient: widget.apiClient,
        autoLoadOnInit: widget.autoLoadOnInit,
        isDarkMode: _themeMode == ThemeMode.dark,
        onToggleTheme: _toggleTheme,
      ),
    );
  }
}
