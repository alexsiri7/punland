package net.interstellarai.punland;

import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.security.MessageDigest;

/**
 * The installed app's package and signing certificate SHA-1, which Google sign-in matches
 * against the project's Android OAuth clients: shown when sign-in fails, so a missing client
 * names the exact fingerprint to add.
 */
@CapacitorPlugin(name = "SigningInfo")
public class SigningInfoPlugin extends Plugin {

    @PluginMethod
    public void get(PluginCall call) {
        try {
            String pkg = getContext().getPackageName();
            PackageInfo info = getContext()
                .getPackageManager()
                .getPackageInfo(pkg, PackageManager.GET_SIGNING_CERTIFICATES);
            Signature[] signatures = info.signingInfo.hasMultipleSigners()
                ? info.signingInfo.getApkContentsSigners()
                : info.signingInfo.getSigningCertificateHistory();
            Signature current = signatures[signatures.length - 1];
            byte[] digest = MessageDigest.getInstance("SHA-1").digest(current.toByteArray());
            StringBuilder sha1 = new StringBuilder();
            for (int i = 0; i < digest.length; i++) {
                if (i > 0) sha1.append(':');
                sha1.append(String.format("%02X", digest[i]));
            }
            JSObject result = new JSObject();
            result.put("packageName", pkg);
            result.put("sha1", sha1.toString());
            call.resolve(result);
        } catch (Exception error) {
            call.reject(error.getMessage());
        }
    }
}
