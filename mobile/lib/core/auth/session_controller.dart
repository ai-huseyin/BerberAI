import 'package:barber_platform_mobile/core/auth/secure_token_storage.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/features/auth/auth_models.dart';
import 'package:barber_platform_mobile/features/auth/auth_repository.dart';
import 'package:flutter/foundation.dart';

/// Authoritative session & role-context controller.
/// Always validates role/shop switches against server-fetched memberships.
class SessionController extends ChangeNotifier {
  SessionController({
    required SecureTokenStorage tokenStorage,
    required AuthRepository authRepository,
  })  : _tokenStorage = tokenStorage,
        _authRepository = authRepository;

  final SecureTokenStorage _tokenStorage;
  final AuthRepository _authRepository;

  UserProfile? _user;
  List<ShopMembershipSummary> _memberships = const [];
  ActiveRoleContext _activeContext = const ActiveRoleContext.customer();
  bool _isBootstrapping = false;
  bool _isDemoSession = false;
  String? _lastError;

  UserProfile? get user => _user;
  bool get isAuthenticated => _user != null;
  bool get isBootstrapping => _isBootstrapping;
  bool get isDemoSession => _isDemoSession;
  String? get lastError => _lastError;
  List<ShopMembershipSummary> get activeMemberships =>
      _memberships.where((m) => m.isActive).toList();
  ActiveRoleContext get activeContext => _activeContext;
  bool get hasMultipleContexts => activeMemberships.isNotEmpty;

  Future<void> bootstrap() async {
    _isBootstrapping = true;
    _lastError = null;
    notifyListeners();
    try {
      final tokens = await _tokenStorage.readTokens();
      if (tokens == null) {
        _clearInMemory();
        return;
      }
      await loadIdentityFromServer();
    } on ApiException catch (e) {
      if (e.kind == ApiErrorKind.unauthorized) {
        await _tokenStorage.clearTokens();
        _clearInMemory();
      } else {
        _lastError = e.message;
      }
    } finally {
      _isBootstrapping = false;
      notifyListeners();
    }
  }

  Future<void> completeLogin(AuthTokenPair tokens) async {
    await _tokenStorage.saveTokens(tokens);
    await loadIdentityFromServer();
  }

  Future<void> loadIdentityFromServer() async {
    final profile = await _authRepository.fetchMe();
    final memberships = await _authRepository.fetchMyMemberships();
    _user = profile;
    _memberships = List.unmodifiable(memberships);
    _lastError = null;

    // Re-validate current context against authoritative server memberships.
    if (_activeContext.mode == ActiveRoleMode.shopMember) {
      final currentShopId = _activeContext.membership?.shopId;
      final matched = activeMemberships
          .where((m) => m.shopId == currentShopId)
          .firstOrNull;
      _activeContext = matched != null
          ? ActiveRoleContext.shopMember(matched)
          : const ActiveRoleContext.customer();
    }
    notifyListeners();
  }

  /// Switches to customer context. Always permitted for an authenticated user.
  void switchToCustomer() {
    _activeContext = const ActiveRoleContext.customer();
    notifyListeners();
  }

  /// Fail-closed switch to a shop membership context.
  /// Rejects any membership not verified as active from the server.
  bool switchToShopMembership(String shopId) {
    final verified =
        activeMemberships.where((m) => m.shopId == shopId).firstOrNull;
    if (verified == null) {
      return false;
    }
    _activeContext = ActiveRoleContext.shopMember(verified);
    notifyListeners();
    return true;
  }

  /// Debug-only quick demo entry as a customer.
  void enterDemoCustomer() {
    if (!kDebugMode) return;
    _isDemoSession = true;
    _lastError = null;
    _user = const UserProfile(
      id: 'demo-customer-1',
      displayName: 'Emre Yılmaz (Demo)',
      status: 'active',
      platformRoles: <String>['customer'],
      mfaEnabled: false,
    );
    _memberships = const <ShopMembershipSummary>[];
    _activeContext = const ActiveRoleContext.customer();
    notifyListeners();
  }

  /// Debug-only quick demo entry as a barber / shop owner.
  void enterDemoBarber() {
    if (!kDebugMode) return;
    const demoMembership = ShopMembershipSummary(
      membershipId: 'demo-mem-1',
      shopId: 'demo-shop-1',
      shopName: 'Moda Blade Studio',
      shopSlug: 'moda-blade-studio',
      role: 'owner',
      status: 'active',
    );
    _isDemoSession = true;
    _lastError = null;
    _user = const UserProfile(
      id: 'demo-barber-1',
      displayName: 'Kemal Usta (Demo)',
      status: 'active',
      platformRoles: <String>['customer', 'barber'],
      mfaEnabled: true,
    );
    _memberships = const <ShopMembershipSummary>[demoMembership];
    _activeContext = const ActiveRoleContext.shopMember(demoMembership);
    notifyListeners();
  }

  Future<void> logout() async {
    if (!_isDemoSession) {
      try {
        await _authRepository.logout();
      } catch (_) {
        // Clear local secure storage even if network logout fails.
      }
      await _tokenStorage.clearTokens();
    }
    _clearInMemory();
    notifyListeners();
  }

  /// Executes KVKK two-step account deletion and clears local session state.
  Future<AccountDeletionResult> deleteAccount({String? reason}) async {
    final request =
        await _authRepository.requestAccountDeletion(reason: reason);
    final result =
        await _authRepository.confirmAccountDeletion(request.requestId);
    await _tokenStorage.clearTokens();
    _clearInMemory();
    notifyListeners();
    return result;
  }

  void _clearInMemory() {
    _user = null;
    _memberships = const [];
    _activeContext = const ActiveRoleContext.customer();
    _isDemoSession = false;
  }
}
