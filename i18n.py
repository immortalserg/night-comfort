import os
import locale

TRANSLATIONS = {
    "ru": {
        "Sync": "Синхр.",
        "DDC off": "DDC выкл.",
        "DDC/CI monitor bus": "Шина DDC/CI монитора",
        "SW": "ПО",
        "Day": "День",
        "Evening": "Вечер",
        "Night": "Ночь",
        "Tray": "Трей",
        "Open": "Открыть",
        "Quit": "Выход",
        "No DDC/CI monitors detected. Check ddcutil detect.": "Мониторы DDC/CI не найдены. Проверьте ddcutil detect.",
        "Select a DDC bus first": "Сначала выберите шину DDC",
        "Assign a different bus to each monitor": "Выберите отдельную шину для каждого монитора",
        "Laptop backlight": "Экран ноутбука",
        "Save profile": "Сохранить профиль",
        "Profile": "Профиль",
        "Profile saved": "Профиль сохранён",
        "DDC applied": "DDC применено",
        "Applied": "Применено"
    },
    "fr": {
        "Sync": "Synchro",
        "DDC off": "DDC dés.",
        "DDC/CI monitor bus": "Bus DDC/CI du moniteur",
        "SW": "Log.",
        "Day": "Jour",
        "Evening": "Soir",
        "Night": "Nuit",
        "Tray": "Zone",
        "Open": "Ouvrir",
        "Quit": "Quitter",
        "No DDC/CI monitors detected. Check ddcutil detect.": "Aucun moniteur DDC/CI détecté. Vérifiez ddcutil detect.",
        "Select a DDC bus first": "Sélectionnez un bus DDC",
        "Assign a different bus to each monitor": "Attribuez un bus différent à chaque moniteur",
        "Laptop backlight": "Écran du portable",
        "Save profile": "Enregistrer le profil",
        "Profile": "Profil",
        "Profile saved": "Profil enregistré",
        "DDC applied": "DDC appliqué",
        "Applied": "Appliqué"
    },
    "de": {
        "Sync": "Sync",
        "DDC off": "DDC aus",
        "DDC/CI monitor bus": "DDC/CI-Bus des Monitors",
        "SW": "SW",
        "Day": "Tag",
        "Evening": "Abend",
        "Night": "Nacht",
        "Tray": "Tray",
        "Open": "Öffnen",
        "Quit": "Beenden",
        "No DDC/CI monitors detected. Check ddcutil detect.": "Keine DDC/CI-Monitore erkannt. Prüfen Sie ddcutil detect.",
        "Select a DDC bus first": "Zuerst einen DDC-Bus wählen",
        "Assign a different bus to each monitor": "Jedem Monitor einen eigenen Bus zuweisen",
        "Laptop backlight": "Laptop-Bildschirm",
        "Save profile": "Profil speichern",
        "Profile": "Profil",
        "Profile saved": "Profil gespeichert",
        "DDC applied": "DDC angewendet",
        "Applied": "Angewendet"
    },
    "it": {
        "Sync": "Sincr.",
        "DDC off": "DDC off",
        "DDC/CI monitor bus": "Bus DDC/CI del monitor",
        "SW": "SW",
        "Day": "Giorno",
        "Evening": "Sera",
        "Night": "Notte",
        "Tray": "Tray",
        "Open": "Apri",
        "Quit": "Esci",
        "No DDC/CI monitors detected. Check ddcutil detect.": "Nessun monitor DDC/CI rilevato. Verifica ddcutil detect.",
        "Select a DDC bus first": "Seleziona prima un bus DDC",
        "Assign a different bus to each monitor": "Assegna un bus diverso a ogni monitor",
        "Laptop backlight": "Schermo portatile",
        "Save profile": "Salva profilo",
        "Profile": "Profilo",
        "Profile saved": "Profilo salvato",
        "DDC applied": "DDC applicato",
        "Applied": "Applicato"
    },
    "lb": {
        "Sync": "Synchron",
        "DDC off": "DDC aus",
        "DDC/CI monitor bus": "DDC/CI-Bus vum Monitor",
        "SW": "SW",
        "Day": "Dag",
        "Evening": "Owend",
        "Night": "Nuecht",
        "Tray": "Tray",
        "Open": "Opmaachen",
        "Quit": "Zoumaachen",
        "No DDC/CI monitors detected. Check ddcutil detect.": "Keng DDC/CI-Monitore fonnt. Kontrolléiert ddcutil detect.",
        "Select a DDC bus first": "Wielt fir d'éischt en DDC-Bus",
        "Assign a different bus to each monitor": "Wielt fir all Monitor en eegene Bus",
        "Laptop backlight": "Laptop-Bildschierm",
        "Save profile": "Profil späicheren",
        "Profile": "Profil",
        "Profile saved": "Profil gespäichert",
        "DDC applied": "DDC applizéiert",
        "Applied": "Applizéiert"
    },
    "es": {
        "Sync": "Sinc.",
        "DDC off": "DDC des.",
        "DDC/CI monitor bus": "Bus DDC/CI del monitor",
        "SW": "SW",
        "Day": "Día",
        "Evening": "Tarde",
        "Night": "Noche",
        "Tray": "Bandeja",
        "Open": "Abrir",
        "Quit": "Salir",
        "No DDC/CI monitors detected. Check ddcutil detect.": "No se detectaron monitores DDC/CI. Comprueba ddcutil detect.",
        "Select a DDC bus first": "Selecciona primero un bus DDC",
        "Assign a different bus to each monitor": "Asigna un bus distinto a cada monitor",
        "Laptop backlight": "Pantalla portátil",
        "Save profile": "Guardar perfil",
        "Profile": "Perfil",
        "Profile saved": "Perfil guardado",
        "DDC applied": "DDC aplicado",
        "Applied": "Aplicado"
    }
}


def language():
    candidates = [os.environ.get('NIGHT_COMFORT_LANG', '')]
    candidates += os.environ.get('LANGUAGE', '').split(':')
    candidates += [os.environ.get(k, '') for k in ('LC_ALL', 'LC_MESSAGES', 'LANG')]
    candidates.append(locale.getlocale()[0] or '')
    for value in candidates:
        lang = value.split('.')[0].replace('-', '_').split('_')[0].lower()
        if lang in TRANSLATIONS or lang == 'en':
            return lang
    return 'en'


def tr(message):
    return TRANSLATIONS.get(language(), {}).get(message, message)
