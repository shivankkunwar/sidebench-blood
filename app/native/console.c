// A console without a window, for the programs Sidebench starts. A window program on Windows has no
// console, so Windows opens a black window for every `git` it runs. Programs started by a process that
// has a console share it: borrow a hidden one once, before the first of them.
#include <stdint.h>

#ifdef _WIN32
#include <windows.h>

static INIT_ONCE once = INIT_ONCE_STATIC_INIT;
static uint64_t have;

static BOOL CALLBACK borrow(PINIT_ONCE o, PVOID arg, PVOID *out) {
    (void)o; (void)arg; (void)out;
    if (GetConsoleCP() != 0) { have = 1; return TRUE; }  // started from a terminal
    wchar_t dir[MAX_PATH], cmd[MAX_PATH + 32];
    UINT n = GetSystemDirectoryW(dir, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) return TRUE;
    lstrcpyW(cmd, L"\"");
    lstrcatW(cmd, dir);
    lstrcatW(cmd, L"\\cmd.exe\" /d /q /k");
    STARTUPINFOW si = { .cb = sizeof si };
    PROCESS_INFORMATION pi = { 0 };
    if (!CreateProcessW(NULL, cmd, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, NULL, &si, &pi)) return TRUE;
    for (int i = 0; i < 400 && have == 0; i++) {
        if (AttachConsole(pi.dwProcessId)) have = 1; else Sleep(2);
    }
    // The console lives on while we are attached to it.
    TerminateProcess(pi.hProcess, 0);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return TRUE;
}

uint64_t sidebench_hidden_console(void) {
    InitOnceExecuteOnce(&once, borrow, NULL, NULL);
    return have;
}
#else
uint64_t sidebench_hidden_console(void) { return 1; }
#endif
