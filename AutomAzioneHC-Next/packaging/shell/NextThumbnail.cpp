#include <windows.h>
#include <cwchar>

// This adapter gives the bundled ArcThumb provider a separate registration.
// The original provider stays loaded while Windows holds its class factory.
static HMODULE self_module;
static const CLSID next_class = {0x89d87778,0xb0a6,0x4cf1,{0xbc,0x6f,0x30,0x3d,0x8e,0xbb,0xa1,0xa3}};
static const CLSID arc_class = {0x0f4f5659,0xd383,0x4945,{0xa5,0x34,0x01,0xe1,0xee,0xd1,0xd2,0x3f}};

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) {
        self_module = instance;
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}

using GetClassObject = HRESULT (WINAPI *)(REFCLSID, REFIID, void **);

static GetClassObject load_provider() {
    wchar_t path[32768];
    DWORD length = GetModuleFileNameW(self_module, path, ARRAYSIZE(path));
    if (!length || length >= ARRAYSIZE(path)) return nullptr;
    wchar_t *slash = std::wcsrchr(path, L'\\');
    if (!slash) return nullptr;
    if (wcscpy_s(slash + 1, ARRAYSIZE(path) - (slash + 1 - path), L"arcthumb.dll")) return nullptr;
    HMODULE module = LoadLibraryExW(path, nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!module) return nullptr;
    return reinterpret_cast<GetClassObject>(GetProcAddress(module, "DllGetClassObject"));
}

extern "C" HRESULT WINAPI NextGetClassObject(REFCLSID clsid, REFIID iid, void **out) {
    if (!out) return E_POINTER;
    *out = nullptr;
    if (clsid != next_class) return CLASS_E_CLASSNOTAVAILABLE;
    static GetClassObject provider = load_provider();
    return provider ? provider(arc_class, iid, out) : HRESULT_FROM_WIN32(ERROR_MOD_NOT_FOUND);
}

extern "C" HRESULT WINAPI NextCanUnloadNow() {
    return S_FALSE;
}
