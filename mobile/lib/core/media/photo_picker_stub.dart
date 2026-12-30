import 'package:barber_platform_mobile/core/media/photo_picker.dart';

class PlatformPhotoPicker implements PhotoPickerGateway {
  @override
  Future<PickedPhotoResult?> pickImage({required bool fromCamera}) async {
    return null;
  }
}

PhotoPickerGateway createPlatformPhotoPicker() => PlatformPhotoPicker();
