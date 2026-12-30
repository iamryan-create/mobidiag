package io.github.iamryan_create.mobidiag.helper;

import android.app.WallpaperManager;
import android.content.AttributionSource;
import android.content.Context;
import android.content.ContextWrapper;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.ParcelFileDescriptor;
import android.os.Process;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;

/**
 * Sets the wallpaper of a phone from a computer. The desktop application copies this to the phone, runs it with
 * app_process as the shell user, which Android allows to change the wallpaper since version 10, and removes it.
 *
 * <pre>set FILE 1|2|3    1 is the home screen, 2 the lock screen, 3 both
 * save FILE 1|2     copies the picture that is there now; prints "none" when it is a live one or the default
 * clear FILE 1|2|3  goes back to the one that came with the phone</pre>
 */
public final class Wallpaper {
    private static final String SHELL = "com.android.shell";

    /** The context of the system, in the name of the shell. */
    private static final class ShellContext extends ContextWrapper {
        ShellContext(Context base) {
            super(base);
        }

        @Override
        public String getPackageName() {
            return SHELL;
        }

        @Override
        public String getOpPackageName() {
            return SHELL;
        }

        @Override
        public AttributionSource getAttributionSource() {
            return new AttributionSource.Builder(Process.myUid()).setPackageName(SHELL).build();
        }

        @Override
        public Context getApplicationContext() {
            return this;
        }
    }

    private static Context context() throws Exception {
        Class<?> threads = Class.forName("android.app.ActivityThread");
        Constructor<?> create = threads.getDeclaredConstructor();
        create.setAccessible(true);
        Object thread = create.newInstance();
        // Without these the services of some makers fail while they are created.
        Field current = threads.getDeclaredField("sCurrentActivityThread");
        current.setAccessible(true);
        current.set(null, thread);
        Field system = threads.getDeclaredField("mSystemThread");
        system.setAccessible(true);
        system.setBoolean(thread, true);
        return new ShellContext((Context) threads.getMethod("getSystemContext").invoke(thread));
    }

    private static WallpaperManager manager(Context context) throws Exception {
        IBinder binder = (IBinder) Class.forName("android.os.ServiceManager")
                .getMethod("getService", String.class).invoke(null, Context.WALLPAPER_SERVICE);
        Class<?> service = Class.forName("android.app.IWallpaperManager");
        Object remote = Class.forName("android.app.IWallpaperManager$Stub")
                .getMethod("asInterface", IBinder.class).invoke(null, binder);
        Constructor<WallpaperManager> create =
                WallpaperManager.class.getDeclaredConstructor(service, Context.class, Handler.class);
        create.setAccessible(true);
        return create.newInstance(remote, context, new Handler(Looper.getMainLooper()));
    }

    private static void copy(InputStream from, OutputStream to) throws Exception {
        byte[] block = new byte[1 << 16];
        for (int read = from.read(block); read >= 0; read = from.read(block)) to.write(block, 0, read);
    }

    public static void main(String[] arguments) {
        try {
            Looper.prepareMainLooper();
            WallpaperManager manager = manager(context());
            int which = Integer.parseInt(arguments[2]);
            if (arguments[0].equals("set")) {
                try (InputStream picture = new FileInputStream(arguments[1])) {
                    int id = manager.setStream(picture, null, true, which);
                    System.out.println(id == 0 ? "refused" : "done");
                }
            } else if (arguments[0].equals("clear")) {
                manager.clear(which);
                System.out.println("done");
            } else {
                ParcelFileDescriptor now = manager.getWallpaperFile(which);
                if (now == null) {
                    System.out.println("none");
                } else {
                    try (InputStream from = new ParcelFileDescriptor.AutoCloseInputStream(now);
                            OutputStream to = new FileOutputStream(arguments[1])) {
                        copy(from, to);
                    }
                    System.out.println("done");
                }
            }
            System.out.flush();
        } catch (Throwable problem) {
            Throwable cause = problem.getCause() == null ? problem : problem.getCause();
            System.out.println("failed: Android " + Build.VERSION.RELEASE + ": " + cause);
            System.out.flush();
        }
        System.exit(0); // threads of the system would keep it alive
    }
}
