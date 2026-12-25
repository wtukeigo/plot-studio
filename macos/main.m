// Starts studio.py inside this app, so the Dock shows its own name and icon.
// Resources/python.txt, written by install.sh, names the Python to use:
// line 1 the interpreter, line 2 its shared library.
#import <AppKit/AppKit.h>
#include <dlfcn.h>

int main(int argc, char **argv) {
    @autoreleasepool {
        NSBundle *app = NSBundle.mainBundle;
        NSString *text = [NSString stringWithContentsOfFile:[app pathForResource:@"python" ofType:@"txt"]
                                                   encoding:NSUTF8StringEncoding error:nil];
        NSArray<NSString *> *python = [text componentsSeparatedByString:@"\n"];
        BOOL test = argc == 2 && !strcmp(argv[1], "--smoke-test");
        NSString *file = [app pathForResource:test ? @"smoke" : @"studio" ofType:@"py"];
        void *library = python.count > 1 ? dlopen(python[1].fileSystemRepresentation, RTLD_NOW | RTLD_GLOBAL) : NULL;
        int (*run)(int, char **) = library ? dlsym(library, "Py_BytesMain") : NULL;
        if (run && file) {
            char **args = calloc(argc + 6, sizeof(char *));
            int n = 0;
            args[n++] = (char *)python[0].fileSystemRepresentation;
            args[n++] = "-E";
            args[n++] = "-s";
            args[n++] = "-B";
            args[n++] = (char *)file.fileSystemRepresentation;
            for (int i = 1; i < argc && !test; i++) args[n++] = argv[i];
            int status = run(n, args);
            if (!status || test) return status;
        }
        BOOL ja = [NSLocale.preferredLanguages.firstObject hasPrefix:@"ja"];
        NSAlert *alert = [NSAlert new];
        alert.messageText = [NSString stringWithFormat:ja ? @"%@ を起動できませんでした" : @"%@ could not start",
                             [app objectForInfoDictionaryKey:@"CFBundleName"]];
        alert.informativeText = [NSString stringWithFormat:ja
            ? @"使用する Python を確認してください。\n%@\n\nPython を移動・更新したときは、ソースのフォルダで macos/install.sh を実行し直してください。"
            : @"Check the Python it uses.\n%@\n\nIf you moved or updated Python, run macos/install.sh in the source folder again.",
            python.firstObject ?: @""];
        [alert runModal];
        return 1;
    }
}
