// ignore_for_file: avoid_web_libraries_in_flutter, deprecated_member_use
import 'dart:async';
import 'dart:html' as html;
import 'dart:typed_data';

import 'package:barber_platform_mobile/core/media/photo_picker.dart';

class PlatformPhotoPicker implements PhotoPickerGateway {
  @override
  Future<PickedPhotoResult?> pickImage({required bool fromCamera}) async {
    final completer = Completer<PickedPhotoResult?>();
    final input = html.FileUploadInputElement()..accept = 'image/*';
    if (fromCamera) {
      input.setAttribute('capture', 'user');
    }

    input.onChange.listen((_) {
      final files = input.files;
      if (files == null || files.isEmpty) {
        if (!completer.isCompleted) completer.complete(null);
        return;
      }
      final file = files.first;
      final reader = html.FileReader();
      reader.onLoadEnd.listen((_) {
        final result = reader.result;
        if (result is Uint8List) {
          if (!completer.isCompleted) {
            completer.complete(
              PickedPhotoResult(
                bytes: result,
                fileName: file.name,
                mimeType: file.type.isEmpty ? 'image/jpeg' : file.type,
              ),
            );
          }
        } else if (result is ByteBuffer) {
          if (!completer.isCompleted) {
            completer.complete(
              PickedPhotoResult(
                bytes: Uint8List.view(result),
                fileName: file.name,
                mimeType: file.type.isEmpty ? 'image/jpeg' : file.type,
              ),
            );
          }
        } else {
          if (!completer.isCompleted) completer.complete(null);
        }
      });
      reader.onError.listen((_) {
        if (!completer.isCompleted) completer.complete(null);
      });
      reader.readAsArrayBuffer(file);
    });

    input.click();
    return completer.future.timeout(
      const Duration(minutes: 2),
      onTimeout: () => null,
    );
  }
}

PhotoPickerGateway createPlatformPhotoPicker() => PlatformPhotoPicker();
