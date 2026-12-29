#define WIN32_LEAN_AND_MEAN

#include <windows.h>
#include <commctrl.h>
#include <dwmapi.h>
#include <shellapi.h>
#include <shlobj.h>
#include <wchar.h>

#define APP_TITLE L"VN Revival Languages for T.H.R.U.S.T."
#define IDI_APP 101
#define ID_LANGUAGE 1001
#define ID_INSTALL 1002
#define ID_PROGRESS 1003
#define ID_CHOOSE_GAME 1004
#define WM_INSTALL_COMPLETE (WM_APP + 1)
#define CLIENT_WIDTH 800
#define CLIENT_HEIGHT 510
#define SIDEBAR_WIDTH 286

enum InstallState { STATE_READY, STATE_WORKING, STATE_SUCCESS, STATE_ERROR };

typedef struct {
    HWND window;
    BOOL launch;
    wchar_t runtimeCode[16];
    wchar_t gamePath[MAX_PATH];
} InstallRequest;

typedef struct {
    BOOL success;
    BOOL launch;
    wchar_t gamePath[MAX_PATH];
    wchar_t message[1024];
} InstallResult;

static const COLORREF COLOR_SIDEBAR = RGB(8, 34, 78);
static const COLORREF COLOR_CANVAS_BG = RGB(10, 24, 50);
static const COLORREF COLOR_PANEL = RGB(15, 39, 77);
static const COLORREF COLOR_BORDER = RGB(62, 105, 166);
static const COLORREF COLOR_BLUE = RGB(18, 110, 204);
static const COLORREF COLOR_BLUE_PRESSED = RGB(10, 70, 133);
static const COLORREF COLOR_TEXT = RGB(246, 251, 255);
static const COLORREF COLOR_MUTED = RGB(179, 204, 235);
static const COLORREF COLOR_SUCCESS = RGB(138, 229, 190);
static const COLORREF COLOR_ERROR = RGB(255, 178, 180);
static const COLORREF COLOR_INPUT = RGB(231, 242, 255);
static const COLORREF COLOR_INPUT_TEXT = RGB(16, 40, 78);

static HFONT headingFont;
static HFONT bodyFont;
static HFONT smallFont;
static HFONT brandFont;
static HICON appIcon;
static HBRUSH languageBrush;
static HWND languageCombo;
static HWND installButton;
static HWND chooseGameButton;
static HWND progressBar;
static HWINSTA interactiveWindowStation;
static HDESK interactiveDesktop;
static enum InstallState installState = STATE_READY;
static wchar_t statusMessage[1024] = L"Ready to install.";
static wchar_t selectedGamePath[MAX_PATH] = L"";

static const wchar_t *languages[] = {
    L"中文（简体）", L"русский", L"español", L"español latinoamericano",
    L"português (Brasil)", L"日本語", L"Deutsch", L"한국어", L"français", L"Türkçe",
    L"polski", L"中文（繁體）", L"italiano", L"ไทย", L"Tiếng Việt", L"Bahasa Indonesia",
    L"українська", L"العربية", L"čeština", L"magyar", L"Nederlands", L"فارسی",
    L"română", L"हिन्दी", L"Filipino", L"Ελληνικά", L"български", L"српски",
    L"Kiswahili", L"עברית"
};

static const wchar_t *runtimeCodes[] = {
    L"zh", L"ru", L"es", L"es-419", L"pt-br", L"ja", L"de", L"ko", L"fr", L"tr",
    L"pl", L"zh-tw", L"it", L"th", L"vi", L"id", L"uk", L"ar", L"cs", L"hu",
    L"nl", L"fa", L"ro", L"hi", L"fil", L"el", L"bg", L"sr", L"sw", L"he"
};

static void setFont(HWND control, HFONT font) {
    SendMessageW(control, WM_SETFONT, (WPARAM)font, TRUE);
}

static void drawTextLine(HDC dc, HFONT font, COLORREF color, const wchar_t *text, RECT bounds, UINT format) {
    HFONT previous = (HFONT)SelectObject(dc, font);
    SetTextColor(dc, color);
    SetBkMode(dc, TRANSPARENT);
    DrawTextW(dc, text, -1, &bounds, format);
    SelectObject(dc, previous);
}

static const wchar_t *buttonLabel(void) {
    if (installState == STATE_WORKING) return L"Installing…";
    if (installState == STATE_SUCCESS) return L"Launch game";
    if (installState == STATE_ERROR) return L"Retry";
    return L"Install localization";
}

static void fill(HDC dc, RECT bounds, COLORREF color) {
    HBRUSH brush = CreateSolidBrush(color);
    FillRect(dc, &bounds, brush);
    DeleteObject(brush);
}

static void roundedPanel(HDC dc, RECT bounds, int radius, int lineWidth,
        COLORREF background, COLORREF border) {
    HBRUSH brush = CreateSolidBrush(background);
    HPEN pen = CreatePen(PS_SOLID, lineWidth, border);
    HGDIOBJ oldBrush = SelectObject(dc, brush);
    HGDIOBJ oldPen = SelectObject(dc, pen);
    RoundRect(dc, bounds.left, bounds.top, bounds.right, bounds.bottom, radius, radius);
    SelectObject(dc, oldPen);
    SelectObject(dc, oldBrush);
    DeleteObject(pen);
    DeleteObject(brush);
}

static void paintSidebar(HDC dc, LONG height) {
    const RECT sidebar = {0, 0, SIDEBAR_WIDTH, height};
    fill(dc, sidebar, COLOR_SIDEBAR);
    int saved = SaveDC(dc);
    IntersectClipRect(dc, sidebar.left, sidebar.top, sidebar.right, sidebar.bottom);
    const COLORREF cells[] = {
        RGB(20, 80, 164), RGB(22, 96, 189), RGB(19, 68, 141), RGB(25, 111, 207)
    };
    HPEN grid = CreatePen(PS_SOLID, 2, RGB(17, 56, 119));
    HBRUSH cellBrushes[ARRAYSIZE(cells)];
    for (size_t i = 0; i < ARRAYSIZE(cells); ++i) cellBrushes[i] = CreateSolidBrush(cells[i]);
    SelectObject(dc, grid);
    for (int column = 0, x = -12; x < SIDEBAR_WIDTH + 38; ++column, x += 54) {
        for (int row = 0, y = (column % 2) * 31; y < height + 31; ++row, y += 62) {
            POINT hexagon[] = {{x-36,y}, {x-18,y-31}, {x+18,y-31}, {x+36,y}, {x+18,y+31}, {x-18,y+31}};
            SelectObject(dc, cellBrushes[(row * 3 + column + row / 2) % ARRAYSIZE(cells)]);
            Polygon(dc, hexagon, (int)ARRAYSIZE(hexagon));
        }
    }
    RestoreDC(dc, saved);
    DeleteObject(grid);
    for (size_t i = 0; i < ARRAYSIZE(cells); ++i) DeleteObject(cellBrushes[i]);

    const RECT poster = {25, 48, SIDEBAR_WIDTH - 25, 407};
    roundedPanel(dc, poster, 28, 2, COLOR_SIDEBAR, RGB(141, 211, 255));
    if (appIcon) DrawIconEx(dc, (SIDEBAR_WIDTH - 170) / 2, 78, appIcon, 170, 170, 0, NULL, DI_NORMAL);
    fill(dc, (RECT){54, 258, SIDEBAR_WIDTH - 54, 259}, RGB(85, 154, 222));

    int tracking = SetTextCharacterExtra(dc, 3);
    drawTextLine(dc, smallFont, COLOR_MUTED, L"PROJECT", (RECT){30, 277, SIDEBAR_WIDTH - 30, 298},
        DT_CENTER | DT_SINGLELINE | DT_VCENTER);
    SetTextCharacterExtra(dc, tracking);
    drawTextLine(dc, brandFont, COLOR_TEXT, L"T.H.R.U.S.T.", (RECT){29, 301, SIDEBAR_WIDTH - 29, 351},
        DT_CENTER | DT_SINGLELINE | DT_VCENTER);
#ifdef THRUST_DUAL_EDITION
    drawTextLine(dc, smallFont, COLOR_MUTED, L"Private 0.8.3d", (RECT){40, 356, SIDEBAR_WIDTH - 40, 377},
        DT_CENTER | DT_SINGLELINE | DT_VCENTER);
    drawTextLine(dc, smallFont, COLOR_MUTED, L"Steam Demo 0.8.1", (RECT){40, 378, SIDEBAR_WIDTH - 40, 399},
#elif defined(THRUST_STEAM_DEMO)
    drawTextLine(dc, smallFont, COLOR_MUTED, L"Steam Demo 0.8.1", (RECT){40, 358, SIDEBAR_WIDTH - 40, 384},
#else
    drawTextLine(dc, smallFont, COLOR_MUTED, L"Private 0.8.3d", (RECT){40, 358, SIDEBAR_WIDTH - 40, 384},
#endif
        DT_CENTER | DT_SINGLELINE | DT_VCENTER);
    drawTextLine(dc, smallFont, COLOR_TEXT, L"VN REVIVAL", (RECT){32, 452, SIDEBAR_WIDTH - 32, 478},
        DT_CENTER | DT_SINGLELINE | DT_VCENTER);
}

static void paintInterface(HWND window) {
    PAINTSTRUCT paint;
    HDC dc = BeginPaint(window, &paint);
    RECT client;
    GetClientRect(window, &client);
    fill(dc, client, COLOR_CANVAS_BG);
    paintSidebar(dc, client.bottom);
    fill(dc, (RECT){SIDEBAR_WIDTH, 0, SIDEBAR_WIDTH + 2, client.bottom}, RGB(80, 154, 230));

    drawTextLine(dc, headingFont, COLOR_TEXT, L"Choose a language", (RECT){336, 48, 756, 93},
        DT_SINGLELINE | DT_VCENTER);
    drawTextLine(dc, bodyFont, COLOR_MUTED, L"30 languages for the Windows version of the game.",
        (RECT){338, 102, 756, 133}, DT_SINGLELINE | DT_VCENTER);
    roundedPanel(dc, (RECT){330, 160, 758, 434}, 23, 1, COLOR_PANEL, COLOR_BORDER);
    drawTextLine(dc, smallFont, COLOR_MUTED, L"You can also change the language in the game settings.",
        (RECT){354, 244, 732, 278}, DT_WORDBREAK | DT_NOPREFIX);
    fill(dc, (RECT){354, 350, 734, 351}, COLOR_BORDER);

    COLORREF statusColor = COLOR_MUTED;
    if (installState == STATE_SUCCESS) statusColor = COLOR_SUCCESS;
    if (installState == STATE_ERROR) statusColor = COLOR_ERROR;
    fill(dc, (RECT){354, 376, 357, 395}, statusColor);
    drawTextLine(dc, smallFont, statusColor, statusMessage, (RECT){369, 368, 732, 424},
        DT_WORDBREAK | DT_NOPREFIX | DT_END_ELLIPSIS);
    if (selectedGamePath[0]) {
        drawTextLine(dc, smallFont, COLOR_MUTED, selectedGamePath, (RECT){334, 450, 756, 481},
            DT_SINGLELINE | DT_VCENTER | DT_PATH_ELLIPSIS | DT_NOPREFIX);
    }
    EndPaint(window, &paint);
}

static void drawAction(const DRAWITEMSTRUCT *item, BOOL primary) {
    BOOL pressed = (item->itemState & ODS_SELECTED) != 0;
    BOOL disabled = (item->itemState & ODS_DISABLED) != 0;
    COLORREF background = primary ? COLOR_BLUE : COLOR_CANVAS_BG;
    if (pressed) background = COLOR_BLUE_PRESSED;
    if (disabled) background = COLOR_PANEL;
    COLORREF border = primary && !disabled ? COLOR_TEXT : COLOR_BORDER;
    roundedPanel(item->hDC, item->rcItem, 10, primary ? 2 : 1, background, border);

    RECT textBounds = item->rcItem;
    if (pressed) OffsetRect(&textBounds, 0, 1);
    drawTextLine(item->hDC, primary ? bodyFont : smallFont, disabled ? COLOR_MUTED : COLOR_TEXT,
        primary ? buttonLabel() : L"Game folder…", textBounds,
        DT_CENTER | DT_SINGLELINE | DT_VCENTER | DT_NOPREFIX);
    if (item->itemState & ODS_FOCUS && !(item->itemState & ODS_NOFOCUSRECT)) {
        RECT focus = item->rcItem;
        InflateRect(&focus, -5, -5);
        DrawFocusRect(item->hDC, &focus);
    }
}

static void drawLanguage(const DRAWITEMSTRUCT *item) {
    const BOOL active = (item->itemState & ODS_SELECTED) && !(item->itemState & ODS_COMBOBOXEDIT);
    fill(item->hDC, item->rcItem, active ? COLOR_BLUE : COLOR_INPUT);
    if (item->itemID >= ARRAYSIZE(languages)) return;
    RECT label = item->rcItem;
    label.left += 10;
    label.right -= 5;
    drawTextLine(item->hDC, bodyFont, active ? COLOR_TEXT : COLOR_INPUT_TEXT, languages[item->itemID],
        label, DT_SINGLELINE | DT_VCENTER | DT_NOPREFIX | DT_END_ELLIPSIS);
    if (item->itemState & ODS_FOCUS && !(item->itemState & ODS_NOFOCUSRECT)) {
        RECT focus = item->rcItem;
        InflateRect(&focus, -2, -2);
        DrawFocusRect(item->hDC, &focus);
    }
}

static void chooseGameFolder(HWND window) {
    BROWSEINFOW browse = {0};
    browse.hwndOwner = window;
#ifdef THRUST_DUAL_EDITION
    browse.lpszTitle = L"Choose the T.H.R.U.S.T. Private or Steam Demo game folder";
#elif defined(THRUST_STEAM_DEMO)
    browse.lpszTitle = L"Choose the folder containing the installed T.H.R.U.S.T. Steam Demo";
#else
    browse.lpszTitle = L"Choose the folder containing T.H.R.U.S.T. Private 0.8.3d";
#endif
    browse.ulFlags = BIF_RETURNONLYFSDIRS | BIF_NEWDIALOGSTYLE;
    LPITEMIDLIST item = SHBrowseForFolderW(&browse);
    if (!item) return;
    wchar_t path[MAX_PATH];
    BOOL resolved = SHGetPathFromIDListW(item, path);
    CoTaskMemFree(item);
    if (!resolved) {
        installState = STATE_ERROR;
        wcscpy_s(statusMessage, 1024, L"The selected folder could not be read.");
        InvalidateRect(window, NULL, FALSE);
        return;
    }
    wcsncpy_s(selectedGamePath, MAX_PATH, path, _TRUNCATE);
    installState = STATE_READY;
    SetWindowTextW(installButton, buttonLabel());
    wcscpy_s(statusMessage, 1024, L"Game folder selected. Ready to install.");
    InvalidateRect(window, NULL, FALSE);
}

static BOOL getModuleDirectory(wchar_t *buffer, DWORD count) {
    DWORD length = GetModuleFileNameW(NULL, buffer, count);
    if (length == 0 || length >= count) return FALSE;
    wchar_t *slash = wcsrchr(buffer, L'\\');
    if (!slash) return FALSE;
    *slash = L'\0';
    return TRUE;
}

static BOOL readUtf8File(const wchar_t *path, wchar_t *output, DWORD outputCount) {
    HANDLE file = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
        NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) return FALSE;
    DWORD size = GetFileSize(file, NULL);
    if (size == INVALID_FILE_SIZE || size == 0 || size > 64 * 1024) {
        CloseHandle(file);
        return FALSE;
    }
    char *bytes = (char *)HeapAlloc(GetProcessHeap(), 0, size + 1);
    if (!bytes) {
        CloseHandle(file);
        return FALSE;
    }
    DWORD read = 0;
    BOOL ok = ReadFile(file, bytes, size, &read, NULL);
    CloseHandle(file);
    if (!ok) {
        HeapFree(GetProcessHeap(), 0, bytes);
        return FALSE;
    }
    int converted = MultiByteToWideChar(CP_UTF8, 0, bytes, (int)read,
        output, (int)outputCount - 1);
    HeapFree(GetProcessHeap(), 0, bytes);
    if (converted <= 0) return FALSE;
    output[converted] = L'\0';
    return TRUE;
}

static DWORD WINAPI installWorker(LPVOID parameter) {
    InstallRequest *request = (InstallRequest *)parameter;
    InstallResult *result = (InstallResult *)HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY,
        sizeof(InstallResult));
    if (!result) {
        HeapFree(GetProcessHeap(), 0, request);
        return 1;
    }
    result->launch = request->launch;
    wchar_t baseDirectory[MAX_PATH], temporaryDirectory[MAX_PATH], statusPath[MAX_PATH];
    wchar_t systemDirectory[MAX_PATH], powershell[MAX_PATH], script[MAX_PATH];
    wchar_t commandLine[4096];
    if (!getModuleDirectory(baseDirectory, MAX_PATH)
        || !GetTempPathW(MAX_PATH, temporaryDirectory)
        || !GetTempFileNameW(temporaryDirectory, L"vnr", 0, statusPath)
        || !GetSystemDirectoryW(systemDirectory, MAX_PATH)) {
        wcscpy_s(result->message, 1024, L"Could not prepare the installation process.");
        PostMessageW(request->window, WM_INSTALL_COMPLETE, 0, (LPARAM)result);
        HeapFree(GetProcessHeap(), 0, request);
        return 1;
    }
    DeleteFileW(statusPath);
    _snwprintf_s(powershell, MAX_PATH, _TRUNCATE,
        L"%ls\\WindowsPowerShell\\v1.0\\powershell.exe", systemDirectory);
    _snwprintf_s(script, MAX_PATH, _TRUNCATE, L"%ls\\install.ps1", baseDirectory);
    if (request->gamePath[0] != L'\0') {
        _snwprintf_s(commandLine, 4096, _TRUNCATE,
            L"\"%ls\" -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File \"%ls\" -BaseDirectory \"%ls\" -RuntimeCode \"%ls\" -StatusFile \"%ls\" -GamePath \"%ls\\.\"%ls",
            powershell, script, baseDirectory, request->runtimeCode, statusPath, request->gamePath,
            request->launch ? L" -Launch" : L"");
    } else {
        _snwprintf_s(commandLine, 4096, _TRUNCATE,
            L"\"%ls\" -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File \"%ls\" -BaseDirectory \"%ls\" -RuntimeCode \"%ls\" -StatusFile \"%ls\"",
            powershell, script, baseDirectory, request->runtimeCode, statusPath);
    }

    STARTUPINFOW startup = {0};
    PROCESS_INFORMATION process = {0};
    startup.cb = sizeof(startup);
    BOOL created = CreateProcessW(NULL, commandLine, NULL, NULL, FALSE,
        CREATE_NO_WINDOW, NULL, baseDirectory, &startup, &process);
    if (!created) {
        wcscpy_s(result->message, 1024, L"Could not start Windows PowerShell.");
    } else {
        WaitForSingleObject(process.hProcess, INFINITE);
        DWORD exitCode = 1;
        GetExitCodeProcess(process.hProcess, &exitCode);
        CloseHandle(process.hThread);
        CloseHandle(process.hProcess);
        wchar_t status[2048];
        if (!readUtf8File(statusPath, status, 2048)) {
            wcscpy_s(result->message, 1024, L"The installer ended without a status report.");
        } else if (exitCode == 0 && wcsncmp(status, L"SUCCESS\n", 8) == 0
                   && status[8] && wcslen(status + 8) < MAX_PATH) {
            result->success = TRUE;
            wcscpy_s(result->gamePath, MAX_PATH, status + 8);
            wcscpy_s(result->message, 1024, request->launch
                ? L"Game launched with the selected language."
                : L"Localization installed. You can launch the game now.");
        } else if (wcsncmp(status, L"ERROR\n", 6) == 0) {
            wcsncpy_s(result->message, 1024, status + 6, _TRUNCATE);
        } else {
            wcsncpy_s(result->message, 1024, status, _TRUNCATE);
        }
    }
    DeleteFileW(statusPath);
    PostMessageW(request->window, WM_INSTALL_COMPLETE, 0, (LPARAM)result);
    HeapFree(GetProcessHeap(), 0, request);
    return 0;
}

static void beginInstall(HWND window, BOOL launch) {
    int selection = (int)SendMessageW(languageCombo, CB_GETCURSEL, 0, 0);
    if (selection < 0 || selection >= (int)(sizeof(runtimeCodes) / sizeof(runtimeCodes[0]))) return;
    InstallRequest *request = (InstallRequest *)HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY,
        sizeof(InstallRequest));
    if (!request) return;
    request->window = window;
    request->launch = launch;
    wcsncpy_s(request->runtimeCode, 16, runtimeCodes[selection], _TRUNCATE);
    wcsncpy_s(request->gamePath, MAX_PATH, selectedGamePath, _TRUNCATE);
    HANDLE thread = CreateThread(NULL, 0, installWorker, request, 0, NULL);
    if (!thread) {
        HeapFree(GetProcessHeap(), 0, request);
        installState = STATE_ERROR;
        wcscpy_s(statusMessage, 1024, L"Could not start the installation worker.");
        InvalidateRect(window, NULL, FALSE);
        return;
    }
    CloseHandle(thread);
    installState = STATE_WORKING;
    SetWindowTextW(installButton, buttonLabel());
    wcscpy_s(statusMessage, 1024,
        launch ? L"Launching the game…" : L"Verifying and installing the localization…");
    EnableWindow(languageCombo, FALSE);
    EnableWindow(chooseGameButton, FALSE);
    EnableWindow(installButton, FALSE);
    ShowWindow(progressBar, SW_SHOW);
    SendMessageW(progressBar, PBM_SETMARQUEE, TRUE, 30);
    InvalidateRect(window, NULL, FALSE);
}

static LRESULT CALLBACK windowProcedure(HWND window, UINT message, WPARAM wParam, LPARAM lParam) {
    switch (message) {
        case WM_CREATE: {
            headingFont = CreateFontW(-34, 0, 0, 0, FW_SEMIBOLD, FALSE, FALSE, FALSE,
                DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                CLEARTYPE_QUALITY, DEFAULT_PITCH, L"Segoe UI");
            bodyFont = CreateFontW(-18, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE,
                DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                CLEARTYPE_QUALITY, DEFAULT_PITCH, L"Segoe UI");
            smallFont = CreateFontW(-15, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE,
                DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                CLEARTYPE_QUALITY, DEFAULT_PITCH, L"Segoe UI");
            brandFont = CreateFontW(-36, 0, 0, 0, FW_BOLD, FALSE, FALSE, FALSE,
                DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                CLEARTYPE_QUALITY, DEFAULT_PITCH, L"Segoe UI");
            languageBrush = CreateSolidBrush(COLOR_INPUT);
            languageCombo = CreateWindowW(WC_COMBOBOXW, L"Game language",
                WS_CHILD | WS_VISIBLE | WS_TABSTOP | CBS_DROPDOWNLIST |
                CBS_OWNERDRAWFIXED | CBS_HASSTRINGS | WS_VSCROLL,
                354, 186, 380, 340, window, (HMENU)ID_LANGUAGE, NULL, NULL);
            setFont(languageCombo, bodyFont);
            SendMessageW(languageCombo, CB_SETITEMHEIGHT, (WPARAM)-1, 33);
            SendMessageW(languageCombo, CB_SETITEMHEIGHT, 0, 34);
            for (size_t i = 0; i < sizeof(languages) / sizeof(languages[0]); ++i) {
                SendMessageW(languageCombo, CB_ADDSTRING, 0, (LPARAM)languages[i]);
            }
            // The native default expands to 30 rows, which can extend past the screen.
            SendMessageW(languageCombo, CB_SETMINVISIBLE, 8, 0);
            SendMessageW(languageCombo, CB_SETCURSEL, 1, 0);
            installButton = CreateWindowW(L"BUTTON", L"Install localization",
                WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_OWNERDRAW,
                505, 291, 229, 46, window, (HMENU)ID_INSTALL, NULL, NULL);
            setFont(installButton, bodyFont);
            chooseGameButton = CreateWindowW(L"BUTTON", L"Game folder…",
                WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_OWNERDRAW,
                354, 291, 136, 46, window, (HMENU)ID_CHOOSE_GAME, NULL, NULL);
            setFont(chooseGameButton, smallFont);
            progressBar = CreateWindowExW(0, PROGRESS_CLASSW, NULL,
                WS_CHILD | PBS_MARQUEE | PBS_SMOOTH,
                354, 346, 380, 6, window, (HMENU)ID_PROGRESS, NULL, NULL);
            return 0;
        }
        case WM_PAINT:
            paintInterface(window);
            return 0;
        case WM_ERASEBKGND:
            return 1;
        case WM_CTLCOLORLISTBOX:
            SetTextColor((HDC)wParam, COLOR_INPUT_TEXT);
            SetBkColor((HDC)wParam, COLOR_INPUT);
            return (LRESULT)languageBrush;
        case WM_MEASUREITEM:
            if ((UINT)wParam == ID_LANGUAGE) {
                ((MEASUREITEMSTRUCT *)lParam)->itemHeight = 34;
                return TRUE;
            }
            break;
        case WM_DRAWITEM:
            switch ((UINT)wParam) {
                case ID_INSTALL:
                case ID_CHOOSE_GAME:
                    drawAction((const DRAWITEMSTRUCT *)lParam, (UINT)wParam == ID_INSTALL);
                    return TRUE;
                case ID_LANGUAGE:
                    drawLanguage((const DRAWITEMSTRUCT *)lParam);
                    return TRUE;
            }
            break;
        case WM_COMMAND:
            if (LOWORD(wParam) == ID_LANGUAGE && HIWORD(wParam) == CBN_SELCHANGE
                && installState != STATE_WORKING) {
                installState = STATE_READY;
                SetWindowTextW(installButton, buttonLabel());
                wcscpy_s(statusMessage, 1024, L"Ready to install.");
                InvalidateRect(window, NULL, FALSE);
                return 0;
            }
            if (LOWORD(wParam) == ID_INSTALL) {
                if (installState != STATE_WORKING)
                    beginInstall(window, installState == STATE_SUCCESS);
                return 0;
            }
            if (LOWORD(wParam) == ID_CHOOSE_GAME && installState != STATE_WORKING) {
                chooseGameFolder(window);
                return 0;
            }
            break;
        case WM_INSTALL_COMPLETE: {
            InstallResult *result = (InstallResult *)lParam;
            SendMessageW(progressBar, PBM_SETMARQUEE, FALSE, 0);
            ShowWindow(progressBar, SW_HIDE);
            EnableWindow(languageCombo, TRUE);
            EnableWindow(chooseGameButton, TRUE);
            EnableWindow(installButton, TRUE);
            installState = result->success || result->launch ? STATE_SUCCESS : STATE_ERROR;
            SetWindowTextW(installButton, buttonLabel());
            if (result->success) wcscpy_s(selectedGamePath, MAX_PATH, result->gamePath);
            wcsncpy_s(statusMessage, 1024, result->message, _TRUNCATE);
            HeapFree(GetProcessHeap(), 0, result);
            InvalidateRect(window, NULL, FALSE);
            SetFocus(installButton);
            return 0;
        }
        case WM_CLOSE:
            if (installState == STATE_WORKING) {
                MessageBeep(MB_ICONINFORMATION);
                wcscpy_s(statusMessage, 1024,
                    L"Installation is in progress. Keep this window open until it finishes.");
                InvalidateRect(window, NULL, FALSE);
                return 0;
            }
            DestroyWindow(window);
            return 0;
        case WM_DESTROY:
            DeleteObject(headingFont);
            DeleteObject(bodyFont);
            DeleteObject(smallFont);
            DeleteObject(brandFont);
            DeleteObject(languageBrush);
            PostQuitMessage(0);
            return 0;
    }
    return DefWindowProcW(window, message, wParam, lParam);
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR commandLine, int showCommand) {
    (void)previous;
    (void)commandLine;
    (void)showCommand;
    INITCOMMONCONTROLSEX controls = { sizeof(controls), ICC_STANDARD_CLASSES | ICC_PROGRESS_CLASS };
    InitCommonControlsEx(&controls);
    interactiveWindowStation = OpenWindowStationW(L"WinSta0", FALSE, WINSTA_ALL_ACCESS);
    if (interactiveWindowStation) {
        SetProcessWindowStation(interactiveWindowStation);
        interactiveDesktop = OpenDesktopW(L"Default", 0, FALSE, MAXIMUM_ALLOWED);
        if (interactiveDesktop) SetThreadDesktop(interactiveDesktop);
    }
    HRESULT oleResult = OleInitialize(NULL);
    appIcon = (HICON)LoadImageW(instance, MAKEINTRESOURCEW(IDI_APP), IMAGE_ICON,
        256, 256, LR_SHARED);
    HICON smallIcon = (HICON)LoadImageW(instance, MAKEINTRESOURCEW(IDI_APP), IMAGE_ICON,
        GetSystemMetrics(SM_CXSMICON), GetSystemMetrics(SM_CYSMICON), LR_SHARED);
    if (!appIcon) appIcon = LoadIconW(NULL, IDI_APPLICATION);

    WNDCLASSEXW windowClass = {0};
    windowClass.cbSize = sizeof(windowClass);
    windowClass.lpfnWndProc = windowProcedure;
    windowClass.hInstance = instance;
    windowClass.hCursor = LoadCursorW(NULL, IDC_ARROW);
    windowClass.hIcon = appIcon;
    windowClass.hIconSm = smallIcon ? smallIcon : appIcon;
    windowClass.hbrBackground = NULL;
    windowClass.lpszClassName = L"VNRevivalThrustInstaller";
    if (!RegisterClassExW(&windowClass)) return 1;
    DWORD style = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX | WS_CLIPCHILDREN;
    RECT frame = {0, 0, CLIENT_WIDTH, CLIENT_HEIGHT};
    AdjustWindowRectEx(&frame, style, FALSE, 0);
    HWND window = CreateWindowExW(0, windowClass.lpszClassName, APP_TITLE, style, CW_USEDEFAULT,
        CW_USEDEFAULT, frame.right - frame.left, frame.bottom - frame.top, NULL, NULL, instance, NULL);
    if (!window) return 2;
    const BOOL dark = TRUE;
    DwmSetWindowAttribute(window, DWMWA_USE_IMMERSIVE_DARK_MODE, &dark, sizeof(dark));
    DwmSetWindowAttribute(window, DWMWA_CAPTION_COLOR, &COLOR_SIDEBAR, sizeof(COLOR_SIDEBAR));
    DwmSetWindowAttribute(window, DWMWA_TEXT_COLOR, &COLOR_TEXT, sizeof(COLOR_TEXT));
    ShowWindow(window, SW_SHOWNORMAL);
    UpdateWindow(window);
    SetWindowPos(window, HWND_TOPMOST, 0, 0, 0, 0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW);
    SetForegroundWindow(window);
    SetWindowPos(window, HWND_NOTOPMOST, 0, 0, 0, 0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW);
    MSG message;
    while (GetMessageW(&message, NULL, 0, 0) > 0) {
        TranslateMessage(&message);
        DispatchMessageW(&message);
    }
    if (interactiveDesktop) CloseDesktop(interactiveDesktop);
    if (interactiveWindowStation) CloseWindowStation(interactiveWindowStation);
    if (SUCCEEDED(oleResult)) OleUninitialize();
    return (int)message.wParam;
}
