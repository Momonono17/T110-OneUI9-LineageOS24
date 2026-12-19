package org.t110.settings;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.AlertDialog;
import android.app.UiModeManager;
import android.bluetooth.BluetoothAdapter;
import android.content.Context;
import android.content.Intent;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.media.AudioManager;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.StatFs;
import android.provider.Settings;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

import java.io.BufferedReader;
import java.io.File;
import java.io.InputStreamReader;
import java.util.Locale;

/**
 * T110 Settings: lightweight custom options menu in the spirit of
 * UN1CA, plus a minimal fallback panel (Wi-Fi, Bluetooth, brightness,
 * volume) that keeps working if the transplanted Samsung Settings
 * refuses to start.
 *
 * Rules: no background service, no external dependency, and every
 * switch must do something real through Settings.System/Secure/Global,
 * a public manager API, or the mandatory Magisk root. Options that
 * need a SystemUI/framework patch are listed as unavailable instead
 * of getting a fake switch.
 */
public class MainActivity extends Activity {

    private boolean fr;
    private boolean dark;
    private int bg, card, text, sub, accent;

    private String t(String en, String frText) {
        return fr ? frText : en;
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        fr = Locale.getDefault().getLanguage().startsWith("fr");
        dark = (getResources().getConfiguration().uiMode
                & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES;
        bg = dark ? Color.rgb(0, 0, 0) : Color.rgb(247, 247, 247);
        card = dark ? Color.rgb(28, 28, 30) : Color.WHITE;
        text = dark ? Color.WHITE : Color.rgb(20, 20, 20);
        sub = dark ? Color.rgb(170, 170, 175) : Color.rgb(110, 110, 115);
        accent = Color.rgb(3, 129, 254); // One UI blue

        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(bg);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(16), dp(24), dp(16), dp(24));
        scroll.addView(root);

        TextView title = new TextView(this);
        title.setText("T110 Settings");
        title.setTextSize(30);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setTextColor(text);
        root.addView(title);
        root.addView(caption(t("One UI 9 prototype options",
                "Options du prototype One UI 9")));

        root.addView(section(t("Display", "Affichage")));
        LinearLayout display = card(root);
        addSwitch(display, t("Dark theme", "Thème sombre"),
                t("System night mode", "Mode nuit du système"),
                dark, (v, on) -> {
                    UiModeManager ui = (UiModeManager)
                            getSystemService(Context.UI_MODE_SERVICE);
                    if (ui != null) {
                        ui.setNightMode(on ? UiModeManager.MODE_NIGHT_YES
                                : UiModeManager.MODE_NIGHT_NO);
                    }
                    recreate();
                });
        addChoice(display, t("Animation speed", "Vitesse d'animation"),
                new String[]{"0.5x", "1x", "1.5x", "2x"},
                new float[]{0.5f, 1f, 1.5f, 2f},
                Settings.Global.getFloat(getContentResolver(),
                        Settings.Global.WINDOW_ANIMATION_SCALE, 1f),
                value -> {
                    Settings.Global.putFloat(getContentResolver(),
                            Settings.Global.WINDOW_ANIMATION_SCALE, value);
                    Settings.Global.putFloat(getContentResolver(),
                            Settings.Global.TRANSITION_ANIMATION_SCALE, value);
                    Settings.Global.putFloat(getContentResolver(),
                            "animator_duration_scale", value);
                });
        addChoice(display, t("Font size", "Taille de police"),
                new String[]{"85%", "100%", "115%", "130%"},
                new float[]{0.85f, 1f, 1.15f, 1.3f},
                Settings.System.getFloat(getContentResolver(),
                        Settings.System.FONT_SCALE, 1f),
                value -> Settings.System.putFloat(getContentResolver(),
                        Settings.System.FONT_SCALE, value));
        addChoice(display, t("Screen timeout", "Délai d'extinction"),
                new String[]{"30 s", "1 min", "2 min", "5 min", "10 min"},
                new float[]{30000, 60000, 120000, 300000, 600000},
                Settings.System.getInt(getContentResolver(),
                        Settings.System.SCREEN_OFF_TIMEOUT, 60000),
                value -> Settings.System.putInt(getContentResolver(),
                        Settings.System.SCREEN_OFF_TIMEOUT, (int) value));
        addSwitch(display, t("Auto-rotate", "Rotation automatique"), null,
                Settings.System.getInt(getContentResolver(),
                        Settings.System.ACCELEROMETER_ROTATION, 0) == 1,
                (v, on) -> Settings.System.putInt(getContentResolver(),
                        Settings.System.ACCELEROMETER_ROTATION, on ? 1 : 0));
        addSwitch(display, t("Stay awake while charging",
                        "Écran allumé pendant la charge"), null,
                Settings.Global.getInt(getContentResolver(),
                        Settings.Global.STAY_ON_WHILE_PLUGGED_IN, 0) != 0,
                (v, on) -> Settings.Global.putInt(getContentResolver(),
                        Settings.Global.STAY_ON_WHILE_PLUGGED_IN,
                        on ? 3 : 0)); // AC + USB

        root.addView(section(t("Sound and touch", "Son et tactile")));
        LinearLayout sound = card(root);
        addSwitch(sound, t("Touch sounds", "Sons tactiles"), null,
                Settings.System.getInt(getContentResolver(),
                        Settings.System.SOUND_EFFECTS_ENABLED, 1) == 1,
                (v, on) -> Settings.System.putInt(getContentResolver(),
                        Settings.System.SOUND_EFFECTS_ENABLED, on ? 1 : 0));
        addSwitch(sound, t("Haptic feedback", "Retour haptique"), null,
                Settings.System.getInt(getContentResolver(),
                        Settings.System.HAPTIC_FEEDBACK_ENABLED, 1) == 1,
                (v, on) -> Settings.System.putInt(getContentResolver(),
                        Settings.System.HAPTIC_FEEDBACK_ENABLED, on ? 1 : 0));

        root.addView(section(t("Adblock", "Bloqueur de pub")));
        LinearLayout adblock = card(root);
        boolean hostsOn = new File(
                "/data/adb/modules/t110_oneui9/system/etc/hosts").exists();
        boolean hostsOff = new File(
                "/data/adb/modules/t110_oneui9/system/etc/hosts.off")
                .exists();
        if (hostsOn || hostsOff) {
            addSwitch(adblock, t("Adblock (hosts)", "Bloqueur de pub (hosts)"),
                    t("AdAway list, systemless, applies after reboot",
                      "Liste AdAway, systemless, actif après redémarrage"),
                    hostsOn, (v, on) -> {
                        String cmd = on
                            ? "mv /data/adb/modules/t110_oneui9/system/etc/hosts.off"
                              + " /data/adb/modules/t110_oneui9/system/etc/hosts"
                            : "mv /data/adb/modules/t110_oneui9/system/etc/hosts"
                              + " /data/adb/modules/t110_oneui9/system/etc/hosts.off";
                        if (rootShell(cmd)) {
                            askReboot();
                        } else {
                            toast(t("Root command failed",
                                    "Commande root échouée"));
                            ((Switch) v).setChecked(!on);
                        }
                    });
        } else {
            adblock.addView(rowText(
                    t("Adblock hosts file not found in the module",
                      "Fichier hosts introuvable dans le module")));
        }

        root.addView(section(t("Power menu", "Menu d'alimentation")));
        LinearLayout power = card(root);
        addButton(power, t("Reboot", "Redémarrer"),
                () -> confirmRoot(t("Reboot now?", "Redémarrer maintenant ?"),
                        "reboot"));
        addButton(power, t("Reboot to recovery",
                        "Redémarrer en recovery"),
                () -> confirmRoot(t("Reboot to recovery?",
                        "Redémarrer en recovery ?"), "reboot recovery"));
        addButton(power, t("Reboot to download mode",
                        "Redémarrer en mode download"),
                () -> confirmRoot(t("Reboot to download mode?",
                        "Redémarrer en mode download ?"),
                        "reboot download"));
        addButton(power, t("Power off", "Éteindre"),
                () -> confirmRoot(t("Power off now?",
                        "Éteindre maintenant ?"), "reboot -p"));

        root.addView(section(t("Fallback panel", "Panneau de secours")));
        root.addView(caption(t(
                "Works even if Samsung Settings does not start",
                "Fonctionne même si les Paramètres Samsung ne démarrent pas")));
        LinearLayout fallback = card(root);
        WifiManager wifi = (WifiManager) getApplicationContext()
                .getSystemService(Context.WIFI_SERVICE);
        addSwitch(fallback, "Wi-Fi", null,
                wifi != null && wifi.isWifiEnabled(), (v, on) -> {
                    if (wifi == null || !wifi.setWifiEnabled(on)) {
                        toast(t("Wi-Fi toggle refused",
                                "Bascule Wi-Fi refusée"));
                        ((Switch) v).setChecked(!on);
                    }
                });
        BluetoothAdapter bt = BluetoothAdapter.getDefaultAdapter();
        addSwitch(fallback, "Bluetooth", null,
                bt != null && bt.isEnabled(), (v, on) -> {
                    boolean ok = bt != null && (on ? bt.enable()
                            : bt.disable());
                    if (!ok) {
                        toast(t("Bluetooth toggle refused",
                                "Bascule Bluetooth refusée"));
                        ((Switch) v).setChecked(!on);
                    }
                });
        addSwitch(fallback, t("Airplane mode", "Mode avion"), null,
                Settings.Global.getInt(getContentResolver(),
                        Settings.Global.AIRPLANE_MODE_ON, 0) == 1,
                (v, on) -> {
                    Settings.Global.putInt(getContentResolver(),
                            Settings.Global.AIRPLANE_MODE_ON, on ? 1 : 0);
                    Intent intent = new Intent(
                            Intent.ACTION_AIRPLANE_MODE_CHANGED);
                    intent.putExtra("state", on);
                    sendBroadcast(intent);
                });
        addSlider(fallback, t("Brightness", "Luminosité"), 255,
                Settings.System.getInt(getContentResolver(),
                        Settings.System.SCREEN_BRIGHTNESS, 128),
                value -> {
                    Settings.System.putInt(getContentResolver(),
                            Settings.System.SCREEN_BRIGHTNESS_MODE,
                            Settings.System.SCREEN_BRIGHTNESS_MODE_MANUAL);
                    Settings.System.putInt(getContentResolver(),
                            Settings.System.SCREEN_BRIGHTNESS,
                            Math.max(1, value));
                });
        AudioManager audio = (AudioManager)
                getSystemService(Context.AUDIO_SERVICE);
        if (audio != null) {
            addSlider(fallback, t("Media volume", "Volume média"),
                    audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC),
                    audio.getStreamVolume(AudioManager.STREAM_MUSIC),
                    value -> audio.setStreamVolume(
                            AudioManager.STREAM_MUSIC, value, 0));
        }
        addButton(fallback, t("Open app list", "Ouvrir la liste des applis"),
                () -> startActivity(new Intent(
                        Settings.ACTION_MANAGE_ALL_APPLICATIONS_SETTINGS)));

        root.addView(section(t("Developer", "Développeur")));
        LinearLayout dev = card(root);
        addSwitch(dev, t("Show touches", "Afficher les touches"), null,
                Settings.System.getInt(getContentResolver(),
                        "show_touches", 0) == 1,
                (v, on) -> Settings.System.putInt(getContentResolver(),
                        "show_touches", on ? 1 : 0));
        addSwitch(dev, t("Pointer location", "Position du pointeur"), null,
                Settings.System.getInt(getContentResolver(),
                        "pointer_location", 0) == 1,
                (v, on) -> Settings.System.putInt(getContentResolver(),
                        "pointer_location", on ? 1 : 0));
        // ADB over Wi-Fi on fixed port 5555, enabled early at
        // boot by t110-bootlog for testing (docs/BOOTLOG.md).
        // Open on the local network: test use only.
        addSwitch(dev, t("ADB over Wi-Fi (port 5555)",
                        "ADB en Wi-Fi (port 5555)"),
                t("Open on the local network, test use only. "
                  + "Address in /sdcard/t110-adb-wifi.txt",
                  "Ouvert sur le réseau local, test uniquement. "
                  + "Adresse dans /sdcard/t110-adb-wifi.txt"),
                !"0".equals(prop("persist.t110.adb_wifi")),
                (v, on) -> {
                    String cmd = on
                        ? "setprop persist.t110.adb_wifi 1; "
                          + "setprop service.adb.tcp.port 5555; "
                          + "stop adbd; start adbd"
                        : "setprop persist.t110.adb_wifi 0; "
                          + "setprop service.adb.tcp.port -1; "
                          + "stop adbd; start adbd";
                    if (!rootShell(cmd)) {
                        toast(t("Root command failed",
                                "Commande root échouée"));
                        ((Switch) v).setChecked(!on);
                    }
                });

        root.addView(section(t("Not available yet",
                "Pas encore disponible")));
        LinearLayout unavailable = card(root);
        String[] missing = {
            t("Network speed in the status bar: needs a SystemUI patch",
              "Vitesse réseau dans la barre de statut : demande un patch SystemUI"),
            t("Double-tap to turn the screen off: needs a framework patch",
              "Double tap pour éteindre : demande un patch framework"),
            t("Quick panel blur: off for RAM and GPU reasons",
              "Flou du panneau rapide : désactivé pour la RAM et le GPU"),
            t("Secure-app screenshots: needs a framework patch",
              "Captures dans les applis sécurisées : demande un patch framework"),
            t("App downgrade / old targetSdk: needs a framework patch",
              "Downgrade d'applis / ancien targetSdk : demande un patch framework"),
        };
        for (String line : missing) {
            unavailable.addView(rowText(line));
        }

        root.addView(section(t("About", "À propos")));
        LinearLayout about = card(root);
        about.addView(rowText(t("Model: ", "Modèle : ") + Build.MODEL
                + " (" + Build.DEVICE + ")"));
        about.addView(rowText("Android " + Build.VERSION.RELEASE
                + " (SDK " + Build.VERSION.SDK_INT + ")"));
        about.addView(rowText("One UI: " + prop("ro.build.version.oneui")));
        about.addView(rowText(t("Build: ", "Build : ")
                + Build.FINGERPRINT));
        about.addView(rowText(t("Kernel: ", "Noyau : ")
                + System.getProperty("os.version")));
        ActivityManager am = (ActivityManager)
                getSystemService(Context.ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
        if (am != null) {
            am.getMemoryInfo(mi);
            about.addView(rowText(t("RAM: ", "RAM : ")
                    + (mi.availMem / 1048576) + " / "
                    + (mi.totalMem / 1048576) + " MB"));
        }
        StatFs stat = new StatFs(Environment.getDataDirectory().getPath());
        about.addView(rowText(t("Storage free: ", "Stockage libre : ")
                + (stat.getAvailableBytes() / 1048576) + " MB"));
        TextView magisk = rowText("Magisk: …");
        about.addView(magisk);
        new Thread(() -> {
            String version = shell("magisk -v");
            String rootCheck = shell("su -c id");
            runOnUiThread(() -> magisk.setText("Magisk: "
                    + (version.isEmpty() ? t("not found", "introuvable")
                            : version)
                    + "\nRoot: "
                    + (rootCheck.contains("uid=0")
                            ? t("active", "actif")
                            : t("not confirmed", "non confirmé"))));
        }).start();

        setContentView(scroll);
    }

    // --- small UI helpers, One UI style cards ---

    private int dp(int value) {
        return (int) (value * getResources().getDisplayMetrics().density);
    }

    private TextView caption(String textValue) {
        TextView view = new TextView(this);
        view.setText(textValue);
        view.setTextColor(sub);
        view.setTextSize(14);
        view.setPadding(0, dp(2), 0, dp(8));
        return view;
    }

    private TextView section(String textValue) {
        TextView view = new TextView(this);
        view.setText(textValue);
        view.setTextColor(accent);
        view.setTextSize(15);
        view.setTypeface(Typeface.DEFAULT_BOLD);
        view.setPadding(dp(4), dp(18), 0, dp(6));
        return view;
    }

    private LinearLayout card(LinearLayout root) {
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(card);
        shape.setCornerRadius(dp(24));
        layout.setBackground(shape);
        layout.setPadding(dp(18), dp(10), dp(18), dp(10));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        root.addView(layout, params);
        return layout;
    }

    private TextView rowText(String textValue) {
        TextView view = new TextView(this);
        view.setText(textValue);
        view.setTextColor(text);
        view.setTextSize(15);
        view.setPadding(0, dp(10), 0, dp(10));
        return view;
    }

    private interface SwitchAction {
        void run(View view, boolean on);
    }

    private void addSwitch(LinearLayout parent, String label,
            String detail, boolean initial, SwitchAction action) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(0, dp(8), 0, dp(8));
        LinearLayout labels = new LinearLayout(this);
        labels.setOrientation(LinearLayout.VERTICAL);
        TextView name = new TextView(this);
        name.setText(label);
        name.setTextColor(text);
        name.setTextSize(16);
        labels.addView(name);
        if (detail != null) {
            TextView subView = new TextView(this);
            subView.setText(detail);
            subView.setTextColor(sub);
            subView.setTextSize(13);
            labels.addView(subView);
        }
        row.addView(labels, new LinearLayout.LayoutParams(0,
                ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        Switch toggle = new Switch(this);
        toggle.setChecked(initial);
        toggle.setOnCheckedChangeListener((button, on) -> {
            try {
                action.run(button, on);
            } catch (Exception e) {
                toast(t("Refused: ", "Refusé : ") + e.getMessage());
                button.setChecked(!on);
            }
        });
        row.addView(toggle);
        parent.addView(row);
    }

    private interface ValueAction {
        void run(float value);
    }

    private void addChoice(LinearLayout parent, String label,
            String[] names, float[] values, float current,
            ValueAction action) {
        parent.addView(rowText(label));
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        for (int i = 0; i < names.length; i++) {
            final float value = values[i];
            Button button = new Button(this);
            button.setText(names[i]);
            button.setAllCaps(false);
            boolean selected = Math.abs(current - value) < 0.01f;
            button.setTextColor(selected ? Color.WHITE : text);
            GradientDrawable shape = new GradientDrawable();
            shape.setColor(selected ? accent
                    : (dark ? Color.rgb(44, 44, 46)
                            : Color.rgb(238, 238, 240)));
            shape.setCornerRadius(dp(16));
            button.setBackground(shape);
            button.setOnClickListener(v -> {
                try {
                    action.run(value);
                    recreate();
                } catch (Exception e) {
                    toast(t("Refused: ", "Refusé : ") + e.getMessage());
                }
            });
            LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            params.setMargins(dp(2), 0, dp(2), dp(8));
            row.addView(button, params);
        }
        parent.addView(row);
    }

    private interface SliderAction {
        void run(int value);
    }

    private void addSlider(LinearLayout parent, String label, int max,
            int current, SliderAction action) {
        parent.addView(rowText(label));
        SeekBar slider = new SeekBar(this);
        slider.setMax(max);
        slider.setProgress(Math.min(current, max));
        slider.setOnSeekBarChangeListener(
                new SeekBar.OnSeekBarChangeListener() {
                    @Override
                    public void onProgressChanged(SeekBar bar, int value,
                            boolean fromUser) {
                        if (fromUser) {
                            try {
                                action.run(value);
                            } catch (Exception ignored) {
                            }
                        }
                    }

                    @Override
                    public void onStartTrackingTouch(SeekBar bar) {
                    }

                    @Override
                    public void onStopTrackingTouch(SeekBar bar) {
                    }
                });
        parent.addView(slider);
    }

    private void addButton(LinearLayout parent, String label,
            Runnable action) {
        Button button = new Button(this);
        button.setText(label);
        button.setAllCaps(false);
        button.setTextColor(accent);
        button.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
        button.setBackgroundColor(Color.TRANSPARENT);
        button.setOnClickListener(v -> {
            try {
                action.run();
            } catch (Exception e) {
                toast(t("Refused: ", "Refusé : ") + e.getMessage());
            }
        });
        parent.addView(button);
    }

    // --- root and shell ---

    private String shell(String command) {
        try {
            Process process = Runtime.getRuntime()
                    .exec(new String[]{"sh", "-c", command});
            BufferedReader reader = new BufferedReader(
                    new InputStreamReader(process.getInputStream()));
            StringBuilder out = new StringBuilder();
            String line;
            while ((line = reader.readLine()) != null) {
                if (out.length() > 0) {
                    out.append('\n');
                }
                out.append(line);
            }
            process.waitFor();
            return out.toString().trim();
        } catch (Exception e) {
            return "";
        }
    }

    private boolean rootShell(String command) {
        try {
            Process process = Runtime.getRuntime()
                    .exec(new String[]{"su", "-c", command});
            return process.waitFor() == 0;
        } catch (Exception e) {
            return false;
        }
    }

    private String prop(String key) {
        String value = shell("getprop " + key);
        return value.isEmpty() ? "?" : value;
    }

    private void confirmRoot(String message, String command) {
        new AlertDialog.Builder(this)
                .setMessage(message)
                .setPositiveButton(t("Yes", "Oui"), (dialog, which) -> {
                    if (!rootShell(command)) {
                        toast(t("Root command failed",
                                "Commande root échouée"));
                    }
                })
                .setNegativeButton(t("Cancel", "Annuler"), null)
                .show();
    }

    private void askReboot() {
        new AlertDialog.Builder(this)
                .setMessage(t("Applies after reboot. Reboot now?",
                        "Actif après redémarrage. Redémarrer maintenant ?"))
                .setPositiveButton(t("Reboot", "Redémarrer"),
                        (dialog, which) -> rootShell("reboot"))
                .setNegativeButton(t("Later", "Plus tard"), null)
                .show();
    }

    private void toast(String message) {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show();
    }
}
