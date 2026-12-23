/* mobidiag.exe, mobidiag-cli.exe and mobidiag-answer.exe: small programs that start the Python beside them.
 *
 * GUI:    x86_64-w64-mingw32-gcc -municode -mwindows -DMODULE=L"mobidiag.gui" -DPYTHON=L"pythonw.exe"
 * CLI:    x86_64-w64-mingw32-gcc -municode -DMODULE=L"mobidiag" -DPYTHON=L"python.exe" -DWAIT
 * ANSWER: x86_64-w64-mingw32-gcc -municode -DANSWER     (ssh asks it for the password, see gaming/deck.py)
 */
#include <windows.h>
#include <stdlib.h>
#include <wchar.h>

#ifdef ANSWER

int wmain(void)
{
    static wchar_t value[2048];
    static char bytes[8192];
    DWORD length = GetEnvironmentVariableW(L"MOBIDIAG_ANSWER", value, 2048), written;
    if (length == 0 || length >= 2048)
        return 1;
    int size = WideCharToMultiByte(CP_UTF8, 0, value, (int)length, bytes, sizeof bytes - 1, NULL, NULL);
    bytes[size++] = '\n';
    return WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), bytes, (DWORD)size, &written, NULL) ? 0 : 1;
}

#else

/* What follows the program's own name on the command line, exactly as it was written. */
static const wchar_t *arguments(void)
{
    const wchar_t *line = GetCommandLineW();
    if (*line == L'"') {
        for (line++; *line && *line != L'"'; line++) {}
        if (*line) line++;
    } else {
        while (*line && *line != L' ' && *line != L'\t') line++;
    }
    while (*line == L' ' || *line == L'\t') line++;
    return line;
}

#ifdef WAIT
#define INHERIT TRUE
#else
#define INHERIT FALSE
#endif

static int start(void)
{
    static wchar_t program[32768], line[32768];
    DWORD length = GetModuleFileNameW(NULL, program, 32768);
    wchar_t *name = length && length < 32000 ? wcsrchr(program, L'\\') : NULL;
    if (!name)
        return 1;
    wcscpy(name + 1, L"python\\" PYTHON);
    if (_snwprintf(line, 32767, L"\"%ls\" -I -X utf8 -m " MODULE L" %ls", program, arguments()) < 0)
        return 1;

    STARTUPINFOW startup = { .cb = sizeof startup };
#ifndef WAIT
    startup.dwFlags = STARTF_USESTDHANDLES; /* none: a window has nowhere to print to */
#endif
    PROCESS_INFORMATION process;
    if (!CreateProcessW(program, line, NULL, NULL, INHERIT, 0, NULL, NULL, &startup, &process)) {
        MessageBoxW(NULL, L"mobidiag is damaged: install it again.", L"mobidiag", MB_ICONERROR);
        return 1;
    }
    DWORD code = 0;
#ifdef WAIT
    WaitForSingleObject(process.hProcess, INFINITE);
    GetExitCodeProcess(process.hProcess, &code);
#endif
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    return (int)code;
}

#ifdef WAIT
static BOOL WINAPI leave_to_python(DWORD event) { return event == CTRL_C_EVENT || event == CTRL_BREAK_EVENT; }
int wmain(void) { SetConsoleCtrlHandler(leave_to_python, TRUE); return start(); }
#else
int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR line, int show) { return start(); }
#endif

#endif
