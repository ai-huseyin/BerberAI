import 'package:barber_platform_mobile/core/auth/secure_token_storage.dart';
import 'package:barber_platform_mobile/core/auth/session_controller.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/core/widgets/async_state_view.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_try_on_repository.dart';
import 'package:barber_platform_mobile/features/ar_try_on/ar_try_on_screen.dart';
import 'package:barber_platform_mobile/features/auth/auth_models.dart';
import 'package:barber_platform_mobile/features/auth/auth_repository.dart';
import 'package:barber_platform_mobile/features/auth/context_switcher_screen.dart';
import 'package:barber_platform_mobile/features/auth/login_screen.dart';
import 'package:barber_platform_mobile/features/barber/barber_calendar_screen.dart';
import 'package:barber_platform_mobile/features/barber/barber_management_hub_screen.dart';
import 'package:barber_platform_mobile/features/barber/barber_repository.dart';
import 'package:barber_platform_mobile/features/customer/customer_repository.dart';
import 'package:barber_platform_mobile/features/customer/my_bookings_screen.dart';
import 'package:barber_platform_mobile/features/customer/shop_detail_booking_screen.dart';
import 'package:barber_platform_mobile/features/customer/shop_discovery_screen.dart';
import 'package:barber_platform_mobile/features/style_assistant/style_assistant_models.dart';
import 'package:barber_platform_mobile/features/style_assistant/style_assistant_repository.dart';
import 'package:barber_platform_mobile/features/style_assistant/style_assistant_screen.dart';
import 'package:flutter/material.dart';

void main() {
  const apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://localhost:8000',
  );
  final tokenStorage = createPlatformTokenStorage();
  final apiClient = ApiClient(
    baseUrl: apiBaseUrl,
    tokenStorage: tokenStorage,
  );
  final authRepo = AuthRepository(apiClient: apiClient);
  apiClient.setRefreshCallback(authRepo.refreshTokens);

  final sessionController = SessionController(
    tokenStorage: tokenStorage,
    authRepository: authRepo,
  );

  runApp(
    BarberPlatformApp(
      apiClient: apiClient,
      authRepository: authRepo,
      sessionController: sessionController,
    ),
  );
}

class BarberPlatformApp extends StatefulWidget {
  const BarberPlatformApp({
    super.key,
    this.apiClient,
    this.authRepository,
    this.sessionController,
    this.themeController,
    this.skipBootstrap = false,
  });

  final ApiClient? apiClient;
  final AuthRepository? authRepository;
  final SessionController? sessionController;
  final ThemeController? themeController;
  final bool skipBootstrap;

  @override
  State<BarberPlatformApp> createState() => _BarberPlatformAppState();
}

class _BarberPlatformAppState extends State<BarberPlatformApp> {
  late final ApiClient _apiClient;
  late final AuthRepository _authRepository;
  late final SessionController _sessionController;
  late final ThemeController _themeController;
  late final CustomerRepository _customerRepository;
  late final BarberRepository _barberRepository;
  late final StyleAssistantRepository _styleAssistantRepository;
  late final ArTryOnRepository _arTryOnRepository;

  @override
  void initState() {
    super.initState();
    final storage = createPlatformTokenStorage();
    _apiClient = widget.apiClient ??
        ApiClient(baseUrl: 'http://localhost:8000', tokenStorage: storage);
    _authRepository =
        widget.authRepository ?? AuthRepository(apiClient: _apiClient);
    _apiClient.setRefreshCallback(_authRepository.refreshTokens);
    _sessionController = widget.sessionController ??
        SessionController(
          tokenStorage: storage,
          authRepository: _authRepository,
        );
    _themeController = widget.themeController ?? ThemeController();
    _customerRepository = CustomerRepository(apiClient: _apiClient);
    _barberRepository = BarberRepository(apiClient: _apiClient);
    _styleAssistantRepository = StyleAssistantRepository(apiClient: _apiClient);
    _arTryOnRepository = ArTryOnRepository(apiClient: _apiClient);

    if (!widget.skipBootstrap) {
      _sessionController.bootstrap();
    }
  }

  @override
  Widget build(BuildContext context) {
    return ValueListenableBuilder<ThemeMode>(
      valueListenable: _themeController,
      builder: (context, themeMode, _) {
        return MaterialApp(
          title: 'Barber Platform',
          themeMode: themeMode,
          theme: AppTheme.light(),
          darkTheme: AppTheme.dark(),
          home: AnimatedBuilder(
            animation: _sessionController,
            builder: (context, _) {
              if (_sessionController.isBootstrapping) {
                return const Scaffold(
                  body: AsyncStateView(
                    state: AsyncViewState.loading,
                    message: 'Oturum kontrol ediliyor...',
                    child: SizedBox.shrink(),
                  ),
                );
              }
              if (!_sessionController.isAuthenticated) {
                return LoginScreen(
                  authRepository: _authRepository,
                  sessionController: _sessionController,
                );
              }
              return _AuthenticatedShell(
                sessionController: _sessionController,
                themeController: _themeController,
                customerRepository: _customerRepository,
                barberRepository: _barberRepository,
                styleAssistantRepository: _styleAssistantRepository,
                arTryOnRepository: _arTryOnRepository,
              );
            },
          ),
        );
      },
    );
  }
}

class _AuthenticatedShell extends StatefulWidget {
  const _AuthenticatedShell({
    required this.sessionController,
    required this.themeController,
    required this.customerRepository,
    required this.barberRepository,
    required this.styleAssistantRepository,
    required this.arTryOnRepository,
  });

  final SessionController sessionController;
  final ThemeController themeController;
  final CustomerRepository customerRepository;
  final BarberRepository barberRepository;
  final StyleAssistantRepository styleAssistantRepository;
  final ArTryOnRepository arTryOnRepository;

  @override
  State<_AuthenticatedShell> createState() => _AuthenticatedShellState();
}

class _AuthenticatedShellState extends State<_AuthenticatedShell> {
  int _tabIndex = 0;
  HairModelBookingDraft? _pendingHairModel;

  @override
  Widget build(BuildContext context) {
    final activeContext = widget.sessionController.activeContext;
    final isShopMode = activeContext.mode == ActiveRoleMode.shopMember &&
        activeContext.membership != null;

    final isDemo = widget.sessionController.isDemoSession;

    final pages = isShopMode
        ? <Widget>[
            BarberCalendarScreen(
              membership: activeContext.membership!,
              repository: widget.barberRepository,
              isDemoMode: isDemo,
            ),
            BarberManagementHubScreen(
              membership: activeContext.membership!,
            ),
            ContextSwitcherScreen(
              sessionController: widget.sessionController,
              themeController: widget.themeController,
            ),
          ]
        : <Widget>[
            ShopDiscoveryScreen(
              repository: widget.customerRepository,
              isDemoMode: isDemo,
              onOpenStyleAssistant: () => setState(() => _tabIndex = 1),
              onSelectShop: (shop) {
                if (isDemo) {
                  _showDemoShopSheet(context, shop);
                  return;
                }
                Navigator.of(context).push(
                  MaterialPageRoute<void>(
                    builder: (_) => ShopDetailBookingScreen(
                      shopId: shop.id,
                      repository: widget.customerRepository,
                      initialHairModel: _pendingHairModel,
                      onBookingCreated: (_) {
                        setState(() => _pendingHairModel = null);
                        Navigator.of(context).pop();
                        setState(() => _tabIndex = 2);
                      },
                    ),
                  ),
                );
              },
            ),
            StyleAssistantScreen(
              repository: widget.styleAssistantRepository,
              onOpenArTryOn: (styleCode) {
                Navigator.of(context).push(
                  MaterialPageRoute<void>(
                    builder: (_) => ArTryOnScreen(
                      repository: widget.arTryOnRepository,
                      initialStyleCode: styleCode,
                      onTransferToBooking: (draft) {
                        Navigator.of(context).pop();
                        setState(() {
                          _pendingHairModel = draft;
                          _tabIndex = 0;
                        });
                      },
                    ),
                  ),
                );
              },
              onTransferToBooking: (draft) {
                setState(() {
                  _pendingHairModel = draft;
                  _tabIndex = 0;
                });
              },
            ),
            MyBookingsScreen(repository: widget.customerRepository),
            ContextSwitcherScreen(
              sessionController: widget.sessionController,
              themeController: widget.themeController,
            ),
          ];

    final safeIndex = _tabIndex.clamp(0, pages.length - 1);

    return Scaffold(
      body: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 540),
          child: pages[safeIndex],
        ),
      ),
      bottomNavigationBar: Center(
        heightFactor: 1,
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 540),
          child: NavigationBar(
            selectedIndex: safeIndex,
            onDestinationSelected: (idx) => setState(() => _tabIndex = idx),
            destinations: isShopMode
                ? const [
                    NavigationDestination(
                      icon: Icon(Icons.calendar_today_outlined),
                      selectedIcon: Icon(Icons.calendar_today),
                      label: 'Takvim',
                    ),
                    NavigationDestination(
                      icon: Icon(Icons.storefront_outlined),
                      selectedIcon: Icon(Icons.storefront),
                      label: 'Yönetim',
                    ),
                    NavigationDestination(
                      icon: Icon(Icons.swap_horiz),
                      label: 'Profil / Rol',
                    ),
                  ]
                : const [
                    NavigationDestination(
                      icon: Icon(Icons.explore_outlined),
                      selectedIcon: Icon(Icons.explore),
                      label: 'Keşfet',
                    ),
                    NavigationDestination(
                      icon: Icon(Icons.auto_awesome_outlined),
                      selectedIcon: Icon(Icons.auto_awesome),
                      label: 'Stil Asistanı',
                    ),
                    NavigationDestination(
                      icon: Icon(Icons.event_note_outlined),
                      selectedIcon: Icon(Icons.event_note),
                      label: 'Randevularım',
                    ),
                    NavigationDestination(
                      icon: Icon(Icons.person_outline),
                      selectedIcon: Icon(Icons.person),
                      label: 'Profil / Rol',
                    ),
                  ],
          ),
        ),
      ),
    );
  }

  void _showDemoShopSheet(BuildContext context, dynamic shop) {
    showModalBottomSheet<void>(
      context: context,
      backgroundColor: AppColors.darkSurface,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(AppRadius.lg)),
      ),
      builder: (ctx) => Padding(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              shop.name as String,
              style: Theme.of(ctx).textTheme.titleLarge?.copyWith(
                    fontWeight: FontWeight.w700,
                  ),
            ),
            const SizedBox(height: AppSpacing.xs),
            Text(
              '${shop.district}, ${shop.city} • Demo Önizleme',
              style: Theme.of(ctx).textTheme.bodySmall?.copyWith(
                    color: AppColors.darkTextSecondary,
                  ),
            ),
            const SizedBox(height: AppSpacing.md),
            const ListTile(
              contentPadding: EdgeInsets.zero,
              leading: Icon(Icons.content_cut, color: AppColors.primaryOnDark),
              title: Text('Saç Kesimi & Fön'),
              subtitle: Text('40 dk'),
              trailing: Text('₺450', style: TextStyle(fontWeight: FontWeight.w700)),
            ),
            const ListTile(
              contentPadding: EdgeInsets.zero,
              leading: Icon(Icons.face_retouching_natural, color: AppColors.primaryOnDark),
              title: Text('Sakal Tasarımı & Sıcak Havlu'),
              subtitle: Text('25 dk'),
              trailing: Text('₺300', style: TextStyle(fontWeight: FontWeight.w700)),
            ),
            const SizedBox(height: AppSpacing.md),
            ElevatedButton.icon(
              onPressed: () {
                Navigator.of(ctx).pop();
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    content: Text('${shop.name} için demo randevu talebi oluşturuldu.'),
                  ),
                );
              },
              icon: const Icon(Icons.check_circle_outline),
              label: const Text('Demo Randevu Al (14:45)'),
            ),
          ],
        ),
      ),
    );
  }
}
