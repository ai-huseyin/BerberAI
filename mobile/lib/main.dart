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
  final tokenStorage = KeychainKeystoreTokenStorage();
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
    final storage = KeychainKeystoreTokenStorage();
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

    final pages = isShopMode
        ? <Widget>[
            BarberCalendarScreen(
              membership: activeContext.membership!,
              repository: widget.barberRepository,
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
              onSelectShop: (shop) {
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
      body: pages[safeIndex],
      bottomNavigationBar: NavigationBar(
        selectedIndex: safeIndex,
        onDestinationSelected: (idx) => setState(() => _tabIndex = idx),
        destinations: isShopMode
            ? const [
                NavigationDestination(
                  icon: Icon(Icons.calendar_today_outlined),
                  label: 'Takvim',
                ),
                NavigationDestination(
                  icon: Icon(Icons.storefront_outlined),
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
                  label: 'Keşfet',
                ),
                NavigationDestination(
                  icon: Icon(Icons.face_retouching_natural),
                  label: 'Stil Asistanı',
                ),
                NavigationDestination(
                  icon: Icon(Icons.event_note_outlined),
                  label: 'Randevularım',
                ),
                NavigationDestination(
                  icon: Icon(Icons.person_outline),
                  label: 'Profil / Rol',
                ),
              ],
      ),
    );
  }
}
