#!/usr/bin/env python3
"""
Name:         texts.py
Description:  What the screens say in the console's other five languages (texts.bin), found by the English that text.c is given,
              and the characters that the font hasn't: accents, arrows, and the katakana of JIS X 0201, each at its own code there.
Version:      0.1.0
Created:      29-12-2026
Modified:     30-12-2026
Author:       Sebastian Toyos

The dots are drawn here. //? No one who reads Japanese has looked at that column yet.
"""

import re
import sys
import unicodedata
from pathlib import Path

LANGUAGES = ["en", "de", "fr", "es", "it", "ja"]	# the console's order (rom.h's LANGUAGES)
FIRST = 0x80
LATIN = "ÇÑ日本語ÄÖÜÉÈÊÀÂÙÛÎÔÁÍÓÚÌÒ¡¿←→↑↓"	# from FIRST on
KANA_FIRST = 0xA1
KANA = "。「」、・ヲァィゥェォャュョッーアイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワン゛゜"
CODES = 0x60

# The cells there are for it (130: letters.py's letters, in as many lines as it takes), the English, German, French, Spanish, Italian and Japanese.
TABLE = """
36 | PLAY THE DISC THAT IS IN | STARTET DIE EINGELEGTE DISC | LANCE LE DISQUE INSÉRÉ | JUGAR EL DISCO PUESTO | AVVIA IL DISCO INSERITO | ディスクヲ スタート
36 | WHAT IS ON IT: TRACKS, FILES, BYTES | INHALT: TITEL, DATEIEN, BYTES | CONTENU: PISTES, FICHIERS, OCTETS | QUÉ TIENE: PISTAS, ARCHIVOS, BYTES | CONTENUTO: TRACCE, FILE, BYTE | ディスクノ ナカヲ ミル
36 | WHAT IS PLUGGED IN, EVERY BUTTON | WAS ANGESCHLOSSEN IST, JEDE TASTE | CE QUI EST BRANCHÉ, CHAQUE BOUTON | QUÉ HAY CONECTADO, CADA BOTÓN | COSA È COLLEGATO, OGNI TASTO | コントローラーノ テスト
36 | THE GAMES' SAVES: COPY, DELETE | SPIELSTÄNDE: KOPIEREN, LÖSCHEN | SAUVEGARDES: COPIER, EFFACER | PARTIDAS: COPIAR, BORRAR | SALVATAGGI: COPIA, CANCELLA | セーブデータノ コピート サクジョ
36 | A MUSIC CD, OR A GAME'S MUSIC | MUSIK-CD ODER SPIELMUSIK | UN CD AUDIO OU LA MUSIQUE D'UN JEU | UN CD DE MÚSICA, O LA DE UN JUEGO | UN CD MUSICALE O DI UN GIOCO | オンガクCDヲ キク
36 | LANGUAGE, CLOCK, POWER ON | SPRACHE, UHR, EINSCHALTEN | LANGUE, HORLOGE, ALLUMAGE | IDIOMA, HORA, ENCENDIDO | LINGUA, OROLOGIO, ACCENSIONE | ゲンゴ、トケイ、キドウ
36 | NO DISC IN THE DRIVE | KEINE DISC EINGELEGT | PAS DE DISQUE | NO HAY DISCO | NESSUN DISCO | ディスクガ アリマセン
36 | THE DRIVE IS READING THE DISC... | DIE DISC WIRD GELESEN... | LECTURE DU DISQUE... | LEYENDO EL DISCO... | LETTURA DEL DISCO... | ディスクヲ ヨンデイマス
36 | LEFT RIGHT: CHOOSE   A: ENTER | ←→: WÄHLEN   A: ÖFFNEN | ←→: CHOISIR   A: ENTRER | ←→: ELEGIR   A: ENTRAR | ←→: SCEGLI   A: ENTRA | ←→: エラブ   A: ケッテイ
36 | C: START THE CARTRIDGE | C: MODUL STARTEN | C: LANCER LA CARTOUCHE | C: ARRANCAR EL CARTUCHO | C: AVVIA LA CARTUCCIA | C: カートリッジヲ スタート
12 | START: MENU | START: MENÜ | START: MENU | START: MENÚ | START: MENU | START: メニュー
36 | B: BACK | B: ZURÜCK | B: RETOUR | B: VOLVER | B: INDIETRO | B: モドル
36 | B: FILES | B: DATEIEN | B: FICHIERS | B: ARCHIVOS | B: FILE | B: ファイル
36 | LEFT RIGHT: PAGE   START: READ AGAIN | ←→: SEITE   START: NEU LESEN | ←→: PAGE   START: RELIRE | ←→: PÁGINA   START: LEER DE NUEVO | ←→: PAGINA   START: RILEGGI | ←→: ページ   START: ヨミナオス
36 | LEFT RIGHT: PAGE   UP DOWN: MOVE | ←→: SEITE   ↑↓: BEWEGEN | ←→: PAGE   ↑↓: DÉPLACER | ←→: PÁGINA   ↑↓: MOVER | ←→: PAGINA   ↑↓: MUOVI | ←→: ページ   ↑↓: イドウ
36 | LEFT RIGHT: PAGE   A: OPEN | ←→: SEITE   A: ÖFFNEN | ←→: PAGE   A: OUVRIR | ←→: PÁGINA   A: ABRIR | ←→: PAGINA   A: APRI | ←→: ページ   A: ヒラク
36 | LEFT RIGHT: SECTOR   UP DOWN: MOVE | ←→: SEKTOR   ↑↓: BEWEGEN | ←→: SECTEUR   ↑↓: DÉPLACER | ←→: SECTOR   ↑↓: MOVER | ←→: SETTORE   ↑↓: MUOVI | ←→: セクター   ↑↓: イドウ
9 | " INFO " | " INFO " | " INFO " | " INFO " | " INFO " | " INFO "
9 | " TRACKS " | " TITEL " | " PISTES " | " PISTAS " | " TRACCE " | " トラック "
9 | " FILES " | " DATEI " | " FICH. " | " ARCH. " | " FILE " | " ファイル "
9 | " SECTORS " | " SEKTOR " | " SECT. " | " SECT. " | " SETTORI " | " セクター "
36 | READING... | WIRD GELESEN... | LECTURE... | LEYENDO... | LETTURA... | ヨミコミチュウ...
36 | AN AUDIO DISC | EINE AUDIO-DISC | UN DISQUE AUDIO | UN DISCO DE AUDIO | UN DISCO AUDIO | オーディオCD
9 | NAME | NAME | NOM | NOMBRE | NOME | ナマエ
9 | MAKER | FIRMA | ÉDITEUR | FIRMA | AZIENDA | メーカー
9 | PRODUCT | PRODUKT | PRODUIT | PRODUCTO | PRODOTTO | セイヒン
9 | VERSION | VERSION | VERSION | VERSIÓN | VERSIONE | バージョン
9 | DATE | DATUM | DATE | FECHA | DATA | ヒヅケ
9 | DISC | DISC | DISQUE | DISCO | DISCO | ディスク
9 | AREAS | REGIONEN | ZONES | REGIONES | REGIONI | チイキ
9 | CONTROLS | STEUERUNG | MANETTES | CONTROLES | CONTROLLI | ソウサ
9 | LOADS AT | LÄDT NACH | CHARGE À | CARGA EN | CARICA A | ロード
9 | VOLUME | VOLUME | VOLUME | VOLUMEN | VOLUME | ボリューム
9 | TRACKS | TITEL | PISTES | PISTAS | TRACCE | トラック
26 | JAPAN | JAPAN | JAPON | JAPÓN | GIAPPONE | ニホン
26 | ASIA | ASIEN | ASIE | ASIA | ASIA | アジア
26 | AMERICA | AMERIKA | AMÉRIQUE | AMÉRICA | AMERICA | アメリカ
26 | EUROPE | EUROPA | EUROPE | EUROPA | EUROPA | ヨーロッパ
26 | PAD | PAD | MANETTE | MANDO | PAD | パッド
26 | 3D PAD | 3D-PAD | MANETTE 3D | MANDO 3D | PAD 3D | 3Dパッド
26 | MOUSE | MAUS | SOURIS | RATÓN | MOUSE | マウス
26 | KEYBOARD | TASTATUR | CLAVIER | TECLADO | TASTIERA | キーボード
26 | WHEEL | LENKRAD | VOLANT | VOLANTE | VOLANTE | ハンドル
26 | MULTITAP | MULTITAP | MULTITAP | MULTITAP | MULTITAP | マルチタップ
36 | NO IP.BIN HEADER: NOT A SATURN DISC | KEIN IP.BIN: KEINE SATURN-DISC | SANS IP.BIN: PAS UN DISQUE SATURN | SIN IP.BIN: NO ES UN DISCO DE SATURN | SENZA IP.BIN: NON È UN DISCO SATURN | IP.BINガ アリマセン
36 | "TRACK  KIND   START     LENGTH" | "TITEL  ART    BEGINN    LÄNGE" | "PISTE  TYPE   DÉBUT     DURÉE" | "PISTA  TIPO   INICIO    DURACIÓN" | "TRACC. TIPO   INIZIO    DURATA" | "No.    シュルイ   カイシ       ナガサ"
6 | DATA | DATEN | DONN. | DATOS | DATI | データ
6 | AUDIO | AUDIO | AUDIO | AUDIO | AUDIO | オンガク
36 | NO VOLUME, NO FILES | KEIN VOLUME, KEINE DATEIEN | NI VOLUME NI FICHIERS | SIN VOLUMEN NI ARCHIVOS | NESSUN VOLUME, NESSUN FILE | ファイルガ アリマセン
36 | "NAME                          BYTES" | "NAME                          BYTES" | "NOM                          OCTETS" | "NOMBRE                        BYTES" | "NOME                           BYTE" | "ナマエ                             バイト"
7 | FOLDER | ORDNER | DOSSIER | CARPETA | CARTEL. | フォルダ
36 | NO FILES | KEINE DATEIEN | AUCUN FICHIER | NO HAY ARCHIVOS | NESSUN FILE | ファイルガ アリマセン
36 | NO DATA TRACK | KEINE DATENSPUR | PAS DE PISTE DE DONNÉES | SIN PISTA DE DATOS | NESSUNA TRACCIA DATI | データトラックガ アリマセン
36 | "SECTOR        OF       ADDRESS" | "SEKTOR        V.       ADRESSE" | "SECT.         DE       ADRESSE" | "SECTOR        DE       DIRECC." | "SETT.         DI       INDIR." | "セクター          /        アドレス"
30 | SATURN PAD | SATURN-PAD | MANETTE SATURN | MANDO DE SATURN | PAD SATURN | サターン パッド
30 | 3D CONTROL PAD | 3D CONTROL PAD | MANETTE 3D | MANDO 3D | PAD 3D | マルチ コントローラー
30 | ARCADE RACER WHEEL | ARCADE-RACER-LENKRAD | VOLANT ARCADE RACER | VOLANTE ARCADE RACER | VOLANTE ARCADE RACER | レーシング コントローラー
30 | MISSION STICK | MISSION STICK | MISSION STICK | MISSION STICK | MISSION STICK | ミッションスティック
30 | MISSION STICK, TWO | MISSION STICK, ZWEI | MISSION STICK, DEUX | MISSION STICK, DOS | MISSION STICK, DUE | ミッションスティック x2
30 | POINTING DEVICE | ZEIGEGERÄT | POINTEUR | PUNTERO | PUNTATORE | ポインター
30 | MEGA DRIVE PAD, 3 BUTTONS | MEGA-DRIVE-PAD, 3 TASTEN | MANETTE MEGA DRIVE, 3 BOUTONS | MANDO DE MEGA DRIVE, 3 BOTONES | PAD MEGA DRIVE, 3 TASTI | メガドライブ パッド 3ボタン
30 | MEGA DRIVE PAD, 6 BUTTONS | MEGA-DRIVE-PAD, 6 TASTEN | MANETTE MEGA DRIVE, 6 BOUTONS | MANDO DE MEGA DRIVE, 6 BOTONES | PAD MEGA DRIVE, 6 TASTI | メガドライブ パッド 6ボタン
30 | VIRTUA GUN | VIRTUA GUN | VIRTUA GUN | VIRTUA GUN | VIRTUA GUN | バーチャガン
30 | NOT KNOWN | UNBEKANNT | INCONNU | DESCONOCIDO | SCONOSCIUTO | フメイ
6 | PORT 1 | PORT 1 | PORT 1 | PTO. 1 | PORTA1 | ポート 1
6 | PORT 2 | PORT 2 | PORT 2 | PTO. 2 | PORTA2 | ポート 2
14 | "MOVES  X     Y" | "WEG    X     Y" | "MOUV.  X     Y" | "MUEVE  X     Y" | "MOTO   X     Y" | "イドウ   X     Y"
3 | KEY | TST | TCH | TEC | TST | キー
12 | PRESSED | GEDRÜCKT | APPUYÉE | APRETADA | PREMUTO | オン
4 | CAPS | CAPS | MAJ | MAY | MAIU | CAPS
3 | NUM | NUM | NUM | NUM | NUM | NUM
6 | SCROLL | ROLLEN | DÉFIL. | DESPL. | SCORR. | SCROLL
36 | WHERE IT AIMS ISN'T READ | DAS ZIEL WIRD NICHT GELESEN | LA VISÉE N'EST PAS LUE | NO SE LEE A DÓNDE APUNTA | NON SI LEGGE DOVE PUNTA | ネライハ ヨミマセン
36 | PRESS ANY BUTTON | EINE TASTE DRÜCKEN | APPUYEZ SUR UN BOUTON | APRETAR UN BOTÓN | PREMI UN TASTO | ボタンヲ オシテクダサイ
4 | UP | AUF | HAUT | ARR | SU | ウエ
6 | DOWN | AB | BAS | ABAJO | GIÙ | シタ
6 | LEFT | LINKS | GAUCHE | IZQ. | SIN. | ヒダリ
6 | RIGHT | RECHTS | DROITE | DER. | DES. | ミギ
20 | PLUG A CONTROLLER IN | PAD ANSCHLIESSEN | BRANCHEZ UNE MANETTE | CONECTAR UN MANDO | COLLEGA UN PAD | パッドヲ ツナイデクダサイ
23 | HOLD B TO GO BACK | B HALTEN: ZURÜCK | MAINTENIR B: RETOUR | MANTENER B: VOLVER | TIENI B PER USCIRE | Bヲ ナガオシ:モドル
23 | HOLD START TO GO BACK | START HALTEN: ZURÜCK | MAINTENIR START: RETOUR | MANTENER START: VOLVER | TIENI START PER USCIRE | STARTヲ ナガオシ:モドル
22 | STOPPED | GESTOPPT | ARRÊTÉ | DETENIDO | FERMO | テイシ
22 | PLAYING | WIEDERGABE | LECTURE | SONANDO | IN RIPRODUZIONE | サイセイ
22 | PAUSED | PAUSE | PAUSE | EN PAUSA | IN PAUSA | イチジテイシ
22 | THE DRIVE SAID NO | LAUFWERKSFEHLER | ERREUR DU LECTEUR | FALLÓ LA LECTORA | ERRORE DEL LETTORE | ドライブ エラー
12 | REPEAT: OFF | WIEDERH.:AUS | RÉPÉTER: NON | REPETIR: NO | RIPETI: NO | リピート:OFF
12 | REPEAT: ALL | WIEDERH.:ALL | RÉPÉTER TOUT | REPETIR TODO | RIPETI TUTTO | リピート:ALL
12 | REPEAT: ONE | WIEDERH.:1 | RÉPÉTER: UNE | REPETIR: UNA | RIPETI: UNA | リピート:1
5 | TRACK | TITEL | PISTE | PISTA | BRANO | キョク
36 | A: PLAY, PAUSE   LEFT RIGHT: TRACK | A: PLAY, PAUSE   ←→: TITEL | A: LECTURE, PAUSE   ←→: PISTE | A: TOCAR, PAUSA   ←→: PISTA | A: PLAY, PAUSA   ←→: BRANO | A: サイセイ,テイシ   ←→: キョク
36 | L R: 10 SECONDS  C: REPEAT  B: BACK | L R: 10 S  C: WIEDERH.  B: ZURÜCK | L R: 10 S  C: RÉPÉTER  B: RETOUR | L R: 10 S  C: REPETIR  B: VOLVER | L R: 10 S  C: RIPETI  B: INDIETRO | L R: 10ビョウ C: リピート B: モドル
36 | NO MUSIC ON THIS DISC | KEINE MUSIK AUF DIESER DISC | PAS DE MUSIQUE SUR CE DISQUE | ESTE DISCO NO TIENE MÚSICA | NESSUNA MUSICA SU QUESTO DISCO | オンガクガ アリマセン
36 | PUT A MUSIC CD IN | MUSIK-CD EINLEGEN | INSÉREZ UN CD AUDIO | PONER UN CD DE MÚSICA | INSERISCI UN CD MUSICALE | オンガクCDヲ イレテクダサイ
11 | LANGUAGE | SPRACHE | LANGUE | IDIOMA | LINGUA | ゲンゴ
11 | AT POWER ON | BEIM START | À L'ALLUM. | AL PRENDER | ALL'AVVIO | キドウ
11 | DAY | TAG | JOUR | DÍA | GIORNO | ヒ
11 | MONTH | MONAT | MOIS | MES | MESE | ツキ
11 | YEAR | JAHR | ANNÉE | AÑO | ANNO | ネン
11 | HOUR | STUNDE | HEURE | HORA | ORA | ジ
11 | MINUTE | MINUTE | MINUTE | MINUTO | MINUTO | フン
16 | CARTRIDGE, DISC | MODUL, DISC | CARTOUCHE, CD | CARTUCHO, DISCO | CARTUCCIA, DISCO | カートリッジ,ディスク
16 | MENU | MENÜ | MENU | MENÚ | MENU | メニュー
10 | SUNDAY | SONNTAG | DIMANCHE | DOMINGO | DOMENICA | ニチヨウビ
10 | MONDAY | MONTAG | LUNDI | LUNES | LUNEDÌ | ゲツヨウビ
10 | TUESDAY | DIENSTAG | MARDI | MARTES | MARTEDÌ | カヨウビ
10 | WEDNESDAY | MITTWOCH | MERCREDI | MIÉRCOLES | MERCOLEDÌ | スイヨウビ
10 | THURSDAY | DONNERSTAG | JEUDI | JUEVES | GIOVEDÌ | モクヨウビ
10 | FRIDAY | FREITAG | VENDREDI | VIERNES | VENERDÌ | キンヨウビ
10 | SATURDAY | SAMSTAG | SAMEDI | SÁBADO | SABATO | ドヨウビ
32 | THE CLOCK WAS NEVER SET | DIE UHR WURDE NIE GESTELLT | L'HORLOGE N'EST PAS RÉGLÉE | EL RELOJ NUNCA SE PUSO EN HORA | L'OROLOGIO NON È REGOLATO | トケイガ アッテイマセン
36 | UP DOWN: MOVE   LEFT RIGHT: CHANGE | ↑↓: BEWEGEN   ←→: ÄNDERN | ↑↓: DÉPLACER   ←→: CHANGER | ↑↓: MOVER   ←→: CAMBIAR | ↑↓: MUOVI   ←→: CAMBIA | ↑↓: イドウ   ←→: カエル
13 | CONSOLE | KONSOLE | CONSOLE | CONSOLA | CONSOLE | ホンタイ
13 | CARTRIDGE | MODUL | CARTOUCHE | CARTUCHO | CARTUCCIA | カートリッジ
12 | COMMENT | KOMMENTAR | COMMENTAIRE | COMENTARIO | COMMENTO | コメント
6 | BLOCKS | BLÖCKE | BLOCS | BLOQ. | BLOC. | ブロック
7 | BYTES | BYTES | OCTETS | BYTES | BYTE | バイト
5 | FREE | FREI | LIBRE | LIBRE | LIB. | アキ
2 | OF | V. | DE | DE | DI | /
36 | NO SAVES | KEINE SPIELSTÄNDE | AUCUNE SAUVEGARDE | NO HAY PARTIDAS | NESSUN SALVATAGGIO | セーブデータガ アリマセン
36 | NO MEMORY CARTRIDGE | KEIN SPEICHERMODUL | PAS DE CARTOUCHE MÉMOIRE | NO HAY CARTUCHO DE MEMORIA | NESSUNA CARTUCCIA DI MEMORIA | メモリーカートリッジガ アリマセン
36 | THIS MEMORY ISN'T FORMATTED | SPEICHER IST NICHT FORMATIERT | CETTE MÉMOIRE N'EST PAS FORMATÉE | ESTA MEMORIA NO TIENE FORMATO | QUESTA MEMORIA NON È FORMATTATA | フォーマット サレテイマセン
36 | LEFT RIGHT: MEMORY | ←→: SPEICHER | ←→: MÉMOIRE | ←→: MEMORIA | ←→: MEMORIA | ←→: メモリー
36 | LEFT RIGHT: MEMORY   A: FORMAT IT | ←→: SPEICHER   A: FORMATIEREN | ←→: MÉMOIRE   A: FORMATER | ←→: MEMORIA   A: DAR FORMATO | ←→: MEMORIA   A: FORMATTA | ←→: メモリー   A: フォーマット
36 | LEFT RIGHT: MEMORY   UP DOWN: MOVE | ←→: SPEICHER   ↑↓: BEWEGEN | ←→: MÉMOIRE   ↑↓: DÉPLACER | ←→: MEMORIA   ↑↓: MOVER | ←→: MEMORIA   ↑↓: MUOVI | ←→: メモリー   ↑↓: イドウ
36 | A: COPY, MOVE, DELETE   B: BACK | A: KOPIEREN, LÖSCHEN   B: ZURÜCK | A: COPIER, EFFACER   B: RETOUR | A: COPIAR, MOVER, BORRAR   B: VOLVER | A: COPIA, CANCELLA   B: INDIETRO | A: コピー,サクジョ   B: モドル
36 | UP DOWN: MOVE   A: ENTER | ↑↓: BEWEGEN   A: OK | ↑↓: DÉPLACER   A: OK | ↑↓: MOVER   A: ACEPTAR | ↑↓: MUOVI   A: OK | ↑↓: イドウ   A: ケッテイ
33 | NO | NEIN | NON | NO | NO | イイエ
33 | YES | JA | OUI | SÍ | SÌ | ハイ
35 | WRITING: DON'T TURN IT OFF | WIRD GESPEICHERT: NICHT AUSSCHALTEN | ÉCRITURE: NE PAS ÉTEINDRE | ESCRIBIENDO: NO LA APAGUES | SCRITTURA: NON SPEGNERE | カキコミチュウ:デンゲンヲ キラナイデ
35 | IT IS THERE ALREADY. WRITE OVER IT? | SCHON VORHANDEN. ÜBERSCHREIBEN? | ELLE EXISTE DÉJÀ. LA REMPLACER? | YA ESTÁ AHÍ. ¿ESCRIBIR ENCIMA? | ESISTE GIÀ. SOVRASCRIVERE? | スデニ アリマス。ウワガキ シマスカ?
35 | FORMAT IT? ALL IT HAS IS LOST | FORMATIEREN? ALLES GEHT VERLOREN | FORMATER? TOUT SERA PERDU | ¿DAR FORMATO? SE PIERDE TODO | FORMATTARE? SI PERDE TUTTO | フォーマット シマスカ?ゼンブ キエマス
35 | WHAT TO DO WITH IT | WAS SOLL GESCHEHEN? | QUE FAIRE? | ¿QUÉ HACER CON ELLA? | COSA FARE? | ドウ シマスカ?
35 | DELETE THIS SAVE? | DIESEN SPIELSTAND LÖSCHEN? | EFFACER CETTE SAUVEGARDE? | ¿BORRAR ESTA PARTIDA? | CANCELLARE QUESTO SALVATAGGIO? | サクジョ シマスカ?
35 | DELETE EVERY SAVE OF THIS MEMORY? | ALLE SPIELSTÄNDE HIER LÖSCHEN? | EFFACER TOUTES LES SAUVEGARDES? | ¿BORRAR TODAS LAS PARTIDAS? | CANCELLARE TUTTI I SALVATAGGI? | ゼンブ サクジョ シマスカ?
33 | COPY TO THE CARTRIDGE | AUF DAS MODUL KOPIEREN | COPIER VERS LA CARTOUCHE | COPIAR AL CARTUCHO | COPIA SULLA CARTUCCIA | カートリッジヘ コピー
33 | MOVE TO THE CARTRIDGE | AUF DAS MODUL VERSCHIEBEN | DÉPLACER VERS LA CARTOUCHE | MOVER AL CARTUCHO | SPOSTA SULLA CARTUCCIA | カートリッジヘ イドウ
33 | COPY TO THE CONSOLE | AUF DIE KONSOLE KOPIEREN | COPIER VERS LA CONSOLE | COPIAR A LA CONSOLA | COPIA SULLA CONSOLE | ホンタイヘ コピー
33 | MOVE TO THE CONSOLE | AUF DIE KONSOLE VERSCHIEBEN | DÉPLACER VERS LA CONSOLE | MOVER A LA CONSOLA | SPOSTA SULLA CONSOLE | ホンタイヘ イドウ
33 | DELETE | LÖSCHEN | EFFACER | BORRAR | CANCELLA | サクジョ
33 | DELETE ALL OF THEM | ALLE LÖSCHEN | TOUT EFFACER | BORRAR TODAS | CANCELLA TUTTI | ゼンブ サクジョ
36 | COPIED | KOPIERT | COPIÉE | COPIADA | COPIATO | コピー シマシタ
36 | MOVED | VERSCHOBEN | DÉPLACÉE | MOVIDA | SPOSTATO | イドウ シマシタ
36 | DELETED | GELÖSCHT | EFFACÉE | BORRADA | CANCELLATO | サクジョ シマシタ
36 | ALL DELETED | ALLE GELÖSCHT | TOUT EST EFFACÉ | BORRADAS TODAS | TUTTI CANCELLATI | ゼンブ サクジョ シマシタ
36 | FORMATTED | FORMATIERT | FORMATÉE | CON FORMATO NUEVO | FORMATTATA | フォーマット シマシタ
36 | COPIED, BUT NOT DELETED HERE | KOPIERT, HIER NICHT GELÖSCHT | COPIÉE, MAIS PAS EFFACÉE ICI | COPIADA, PERO NO SE BORRÓ AQUÍ | COPIATO, MA NON CANCELLATO QUI | コピー シマシタ,サクジョハ シッパイ
36 | IT COULDN'T BE COPIED | KOPIEREN FEHLGESCHLAGEN | LA COPIE A ÉCHOUÉ | NO SE PUDO COPIAR | COPIA NON RIUSCITA | コピー デキマセンデシタ
36 | IT COULDN'T BE DELETED | LÖSCHEN FEHLGESCHLAGEN | IMPOSSIBLE D'EFFACER | NO SE PUDO BORRAR | CANCELLAZIONE NON RIUSCITA | サクジョ デキマセンデシタ
36 | IT COULDN'T BE FORMATTED | FORMATIEREN FEHLGESCHLAGEN | IMPOSSIBLE DE FORMATER | NO SE PUDO DAR FORMATO | FORMATTAZIONE NON RIUSCITA | フォーマット デキマセンデシタ
36 | THE OTHER MEMORY ISN'T FORMATTED | DER ANDERE SPEICHER IST UNFORMATIERT | L'AUTRE MÉMOIRE N'EST PAS FORMATÉE | LA OTRA MEMORIA NO TIENE FORMATO | L'ALTRA MEMORIA NON È FORMATTATA | アイテガ フォーマット サレテイマセン
36 | IT IS TOO LARGE TO COPY | ZU GROSS ZUM KOPIEREN | TROP GRANDE POUR LA COPIER | ES MUY GRANDE PARA COPIARLA | TROPPO GRANDE DA COPIARE | オオキスギテ コピー デキマセン
36 | SAME NAME AS ONE ABOVE: DELETE THAT | GLEICHER NAME OBEN: ERST DEN LÖSCHEN | MÊME NOM PLUS HAUT: EFFACEZ L'AUTRE | MISMO NOMBRE ARRIBA: BORRAR ESA | STESSO NOME SOPRA: CANCELLA QUELLO | ウエニ オナジ ナマエガ アリマス
36 | IT IS THERE TWICE: DELETE ONE FIRST | DORT DOPPELT: ERST EINEN LÖSCHEN | DÉJÀ LÀ DEUX FOIS: EFFACEZ-EN UNE | YA ESTÁ DOS VECES: BORRAR UNA | C'È GIÀ DUE VOLTE: CANCELLANE UNO | オナジ ナマエガ 2ツ アリマス
36 | DAMAGED: IT CAN'T BE COPIED | BESCHÄDIGT: NICHT KOPIERBAR | ABÎMÉE: COPIE IMPOSSIBLE | DAÑADA: NO SE PUEDE COPIAR | DANNEGGIATO: NON SI PUÒ COPIARE | コワレテイテ コピー デキマセン
36 | DELETE THE OLD ONE THERE FIRST | ERST DEN ALTEN DORT LÖSCHEN | EFFACEZ D'ABORD L'ANCIENNE LÀ-BAS | BORRAR ANTES LA QUE ESTÁ ALLÁ | PRIMA CANCELLA QUELLO GIÀ LÀ | サキニ フルイ データヲ サクジョ
36 | NOT COPIED. THE OLD ONE IS KEPT | NICHT KOPIERT. DER ALTE BLEIBT | NON COPIÉE. L'ANCIENNE EST GARDÉE | NO SE COPIÓ. QUEDA LA ANTERIOR | NON COPIATO. RESTA IL VECCHIO | コピー シッパイ。フルイ データハ ブジ
36 | THE OLD ONE COULDN'T BE PUT BACK | DER ALTE IST VERLOREN | L'ANCIENNE EST PERDUE | SE PERDIÓ LA ANTERIOR | IL VECCHIO È PERSO | フルイ データハ キエマシタ
36 | THERE ISN'T ENOUGH SPACE | NICHT GENUG PLATZ | PAS ASSEZ DE PLACE | NO HAY LUGAR | SPAZIO INSUFFICIENTE | アキガ タリマセン
36 | no disc, or the CD block does not answer | KEINE DISC ODER KEINE ANTWORT | PAS DE DISQUE OU PAS DE RÉPONSE | NO HAY DISCO O NO RESPONDE | NESSUN DISCO O NESSUNA RISPOSTA | ディスクガ ナイカ,オウトウガ アリマセン
36 | the CD block rejected a command | DAS LAUFWERK LEHNT EINEN BEFEHL AB | LE LECTEUR A REFUSÉ UNE COMMANDE | LA LECTORA RECHAZÓ UN COMANDO | IL LETTORE HA RIFIUTATO UN COMANDO | ドライブ エラー
36 | the disc has no IP.BIN header | DIE DISC HAT KEINEN IP.BIN-KOPF | LE DISQUE N'A PAS D'IP.BIN | EL DISCO NO TIENE IP.BIN | IL DISCO NON HA L'IP.BIN | IP.BINガ アリマセン
36 | no first file in the disc's root directory | KEINE ERSTE DATEI AUF DER DISC | PAS DE PREMIER FICHIER | NO HAY PRIMER ARCHIVO EN EL DISCO | NESSUN PRIMO FILE SUL DISCO | サイショノ ファイルガ アリマセン
36 | the IP.BIN's 1st read address can't take the first file | DIE DATEI PASST NICHT AN IHRE STELLE | ADRESSE DE CHARGEMENT INVALIDE | DIRECCIÓN DE CARGA INVÁLIDA | INDIRIZZO DI CARICAMENTO NON VALIDO | ロード アドレスガ タダシク アリマセン
36 | a CPU exception with no handler | UNBEHANDELTE CPU-AUSNAHME | EXCEPTION DU PROCESSEUR | EXCEPCIÓN DEL PROCESADOR | ECCEZIONE DEL PROCESSORE | CPU エラー
36 | a BIOS service this ROM does not have | DIESER BIOS-DIENST FEHLT HIER | SERVICE DU BIOS ABSENT ICI | SERVICIO DE BIOS QUE AQUÍ NO ESTÁ | SERVIZIO DEL BIOS NON PRESENTE | コノ BIOSニ ナイ キノウデス
36 | the IP.BIN is longer than its 16 sectors | DAS IP.BIN IST ZU LANG | L'IP.BIN EST TROP LONG | EL IP.BIN ES DEMASIADO LARGO | L'IP.BIN È TROPPO LUNGO | IP.BINガ ナガスギマス
36 | sector 16 is not an ISO 9660 volume | SEKTOR 16 IST KEIN ISO-9660-VOLUME | LE SECTEUR 16 N'EST PAS ISO 9660 | EL SECTOR 16 NO ES ISO 9660 | IL SETTORE 16 NON È ISO 9660 | セクター16ガ ISO 9660デハ アリマセン
130 | THE DISC CAN'T BE READ | DIE DISC IST NICHT LESBAR | LE DISQUE EST ILLISIBLE | NO SE PUEDE LEER EL DISCO | IL DISCO NON SI LEGGE | ディスクヲ ヨメマセン
130 | SEE THAT IT IS IN WITH ITS LABEL UP, AND THE LID CLOSED. IF IT IS DIRTY, CLEAN IT. | DISC MIT DER SCHRIFT NACH OBEN EINLEGEN UND DEN DECKEL SCHLIESSEN. IST SIE SCHMUTZIG, REINIGEN. | VÉRIFIEZ QU'IL EST EN PLACE, ÉTIQUETTE EN HAUT, ET LE COUVERCLE FERMÉ. S'IL EST SALE, NETTOYEZ-LE. | REVISAR QUE ESTÉ PUESTO, CON LA ETIQUETA HACIA ARRIBA Y LA TAPA CERRADA. SI ESTÁ SUCIO, LIMPIARLO. | CONTROLLA CHE SIA INSERITO, CON L'ETICHETTA IN ALTO E IL COPERCHIO CHIUSO. SE È SPORCO, PULISCILO. | ラベルヲ ウエニシテ イレ、フタヲ シメテクダサイ。 ヨゴレテイタラ フイテクダサイ。
130 | THE DRIVE STOPPED READING THE DISC | DAS LAUFWERK LIEST NICHT WEITER | LE LECTEUR A CESSÉ DE LIRE | LA LECTORA DEJÓ DE LEER EL DISCO | IL LETTORE HA SMESSO DI LEGGERE | ヨミコミガ トマリマシタ
130 | TURN THE CONSOLE OFF AND ON. IF IT HAPPENS AGAIN, THE DISC IS INCOMPLETE OR DAMAGED. | KONSOLE AUS- UND EINSCHALTEN. PASSIERT ES WIEDER, IST DIE DISC UNVOLLSTÄNDIG ODER BESCHÄDIGT. | ÉTEIGNEZ ET RALLUMEZ LA CONSOLE. SI CELA RECOMMENCE, LE DISQUE EST INCOMPLET OU ABÎMÉ. | APAGAR Y PRENDER LA CONSOLA. SI VUELVE A PASAR, EL DISCO ESTÁ INCOMPLETO O DAÑADO. | SPEGNI E RIACCENDI LA CONSOLE. SE SUCCEDE ANCORA, IL DISCO È INCOMPLETO O ROVINATO. | デンゲンヲ イレナオシテクダサイ。 マタ デタラ、ディスクガ コワレテイマス。
130 | THIS IS NOT A SATURN DISC | DAS IST KEINE SATURN-DISC | CE N'EST PAS UN DISQUE SATURN | ESTE DISCO NO ES DE SATURN | NON È UN DISCO PER SATURN | サターンノ ディスクデハ アリマセン
130 | PUT A SATURN GAME IN. IF YOU BURNED THIS ONE, IT CAME OUT WRONG: BURN IT AGAIN. | EIN SATURN-SPIEL EINLEGEN. IST DIE DISC SELBST GEBRANNT, NOCH EINMAL BRENNEN. | METTEZ UN JEU SATURN. SI VOUS AVEZ GRAVÉ CELUI-CI, LA GRAVURE EST RATÉE: RECOMMENCEZ. | PONER UN JUEGO DE SATURN. SI ESTE ES GRABADO, SALIÓ MAL: GRABARLO DE NUEVO. | INSERISCI UN GIOCO PER SATURN. SE L'HAI MASTERIZZATO TU, È VENUTO MALE: RIFALLO. | サターンノ ゲームヲ イレテクダサイ。 ジブンデ ヤイタ ディスクナラ、 ヤキナオシテクダサイ。
130 | THERE IS NO GAME TO START ON THE DISC | AUF DER DISC IST KEIN SPIEL ZUM STARTEN | IL N'Y A PAS DE JEU À LANCER SUR LE DISQUE | EL DISCO NO TIENE UN JUEGO PARA ARRANCAR | SUL DISCO NON C'È UN GIOCO DA AVVIARE | キドウスル ゲームガ アリマセン
130 | THE GAME DOESN'T FIT WHERE THE DISC SAYS IT GOES | DAS SPIEL PASST NICHT AN SEINEN PLATZ | LE JEU NE TIENT PAS LÀ OÙ LE DISQUE VEUT LE METTRE | EL JUEGO NO ENTRA DONDE EL DISCO DICE QUE VA | IL GIOCO NON ENTRA DOVE DICE IL DISCO | ゲームヲ ヨミコム バショガ タダシク アリマセン
130 | THE GAME STOPPED WITH AN ERROR | DAS SPIEL IST ABGESTÜRZT | LE JEU S'EST ARRÊTÉ SUR UNE ERREUR | EL JUEGO SE CORTÓ POR UN ERROR | IL GIOCO SI È FERMATO PER UN ERRORE | ゲームガ エラーデ トマリマシタ
130 | TURN THE CONSOLE OFF AND ON. IF IT HAPPENS AGAIN, SEND US A PHOTO OF THIS SCREEN: | KONSOLE AUS- UND EINSCHALTEN. PASSIERT ES WIEDER, SCHICKT UNS EIN FOTO DIESES BILDSCHIRMS: | ÉTEIGNEZ ET RALLUMEZ LA CONSOLE. SI CELA RECOMMENCE, ENVOYEZ-NOUS UNE PHOTO DE CET ÉCRAN: | APAGAR Y PRENDER LA CONSOLA. SI VUELVE A PASAR, MANDANOS UNA FOTO DE ESTA PANTALLA: | SPEGNI E RIACCENDI LA CONSOLE. SE SUCCEDE ANCORA, MANDACI UNA FOTO DI QUESTA SCHERMATA: | デンゲンヲ イレナオシテクダサイ。 マタ デタラ、コノ ガメンノ シャシンヲ オクッテクダサイ:
130 | THE GAME ASKED FOR SOMETHING THIS BIOS DOESN'T HAVE YET | DAS SPIEL BRAUCHT ETWAS, DAS DIESES BIOS NOCH NICHT HAT | LE JEU DEMANDE QUELQUE CHOSE QUE CE BIOS N'A PAS ENCORE | EL JUEGO PIDIÓ ALGO QUE ESTA BIOS TODAVÍA NO TIENE | IL GIOCO HA CHIESTO QUALCOSA CHE QUESTO BIOS NON HA ANCORA | コノ BIOSニ マダ ナイ キノウガ ツカワレマシタ
130 | SEND US A PHOTO OF THIS SCREEN AND THE GAME'S NAME: | SCHICKT UNS EIN FOTO DIESES BILDSCHIRMS UND DEN NAMEN DES SPIELS: | ENVOYEZ-NOUS UNE PHOTO DE CET ÉCRAN ET LE NOM DU JEU: | MANDANOS UNA FOTO DE ESTA PANTALLA Y EL NOMBRE DEL JUEGO: | MANDACI UNA FOTO DI QUESTA SCHERMATA E IL NOME DEL GIOCO: | コノ ガメンノ シャシント ゲームノ ナマエヲ オクッテクダサイ:
130 | THE START OF THE DISC IS DAMAGED | DER ANFANG DER DISC IST BESCHÄDIGT | LE DÉBUT DU DISQUE EST ABÎMÉ | EL PRINCIPIO DEL DISCO ESTÁ DAÑADO | L'INIZIO DEL DISCO È ROVINATO | ディスクノ ハジメガ コワレテイマス
130 | THE DISC'S FILES CAN'T BE FOUND | DIE DATEIEN DER DISC FEHLEN | LES FICHIERS DU DISQUE SONT INTROUVABLES | NO SE ENCUENTRAN LOS ARCHIVOS DEL DISCO | I FILE DEL DISCO NON SI TROVANO | ディスクノ ファイルガ ミツカリマセン
130 | CLEAN IT AND TRY AGAIN. IF YOU BURNED IT, BURN IT AGAIN. | REINIGEN UND NOCH EINMAL VERSUCHEN. IST SIE SELBST GEBRANNT, NEU BRENNEN. | NETTOYEZ-LE ET RÉESSAYEZ. SI VOUS L'AVEZ GRAVÉ, GRAVEZ-LE À NOUVEAU. | LIMPIARLO Y PROBAR OTRA VEZ. SI ES GRABADO, GRABARLO DE NUEVO. | PULISCILO E RIPROVA. SE L'HAI MASTERIZZATO TU, RIFALLO. | フイテカラ モウイチド タメシテクダサイ。 ジブンデ ヤイタ ディスクナラ、 ヤキナオシテクダサイ。
"""

# Seven rows of seven dots each.
GLYPHS = {
	"日": "#######/#.....#/#.....#/#######/#.....#/#.....#/#######", "本": "...#.../#######/..###../.#.#.#./#..#..#/..###../...#...",
	"語": "##.#####/....#.../##.####./....#.#./##.#####/##..###./##..#.#./##..###.",
	"←": "......./..#..../.#...../#######/.#...../..#..../.......", "→": "......./....#../.....#./#######/.....#./....#../.......",
	"↑": "...#.../..###../.#.#.#./...#.../...#.../...#.../.......", "↓": "...#.../...#.../...#.../.#.#.#./..###../...#.../.......",
	"。": "......./......./......./......./.#...../#.#..../.#.....", "「": "..####./..#..../..#..../..#..../......./......./.......",
	"」": "......./......./......./....#../....#../....#../.####..", "、": "......./......./......./......./#....../.#...../..#....",
	"・": "......./......./...##../...##../......./......./.......", "ヲ": "#######/......#/#######/.....#./.....#./....#../.###...",
	"ァ": "......./......./.#####./.....#./...##../...#.../..#....", "ィ": "......./......./.....#./...##../.##.#../....#../....#..",
	"ゥ": "......./......./...#.../.#####./.#...#./....#../..##...", "ェ": "......./......./......./.#####./...#.../...#.../.#####.",
	"ォ": "......./......./....#../.#####./...##../.##.#../...##..", "ャ": "......./......./..#..../.#####./..#..#./...#.../...#...",
	"ュ": "......./......./......./..###../....#../....#../.#####.", "ョ": "......./......./.#####./.....#./.#####./.....#./.#####.",
	"ッ": "......./......./.#.#.#./.#.#.#./.....#./....#../..##...", "ー": "......./......./......./#######/......./......./.......",
	"ア": "#######/......#/...#.#./...##../...#.../..#..../.#.....", "イ": ".....##/...##../###.#../....#../....#../....#../....#..",
	"ウ": "...#.../#######/#.....#/......#/.....#./....#../..##...", "エ": "......./.#####./...#.../...#.../...#.../#######/.......",
	"オ": "....#../#######/....#../...##../..#.#../##..#../...##..", "カ": "..#..../#######/..#...#/..#...#/..#...#/.#....#/#...##.",
	"キ": "...#.../.#####./...#.../#######/...#.../...#.../...#...", "ク": "..#####/..#...#/.#....#/#....#./....#../..##.../##.....",
	"ケ": ".#...../.######/#...#../....#../....#../...#.../.##....", "コ": "######./.....#./.....#./.....#./.....#./.....#./######.",
	"サ": ".#...#./#######/.#...#./.#...#./.....#./....#../..##...", "シ": ".#...../..#...#/#.....#/.#...#./....#../..##.../##.....",
	"ス": "######./.....#./....#../...#.../..#.#../.#...#./#.....#", "セ": ".#...../.#..###/####..#/.#...#./.#...../.#...../..#####",
	"ソ": "#.....#/.#....#/.#....#/.....#./....#../...#.../.##....", "タ": "..#####/..#...#/.###..#/#...##./....#../...#.../.##....",
	"チ": "....##./.###.../...#.../#######/...#.../..#..../.#.....", "ツ": "#..#..#/.#..#.#/.#..#.#/.....#./....#../...#.../.##....",
	"テ": ".#####./......./#######/...#.../...#.../..#..../.#.....", "ト": "..#..../..#..../..###../..#..#./..#..../..#..../..#....",
	"ナ": "...#.../...#.../#######/...#.../...#.../..#..../.#.....", "ニ": "......./.#####./......./......./......./#######/.......",
	"ヌ": "######./.....#./.#..#../..##.../...##../..#..#./##.....", "ネ": "...#.../######./....#../...#.../.####../#..#.##/...#...",
	"ノ": "......#/......#/.....#./.....#./....#../..##.../##.....", "ハ": "......./..#.#../..#..#./.#...#./.#....#/#.....#/#.....#",
	"ヒ": "#....../#....#./#####../#....../#....../#....../.######", "フ": "#######/......#/......#/.....#./....#../...#.../.##....",
	"ヘ": "......./..#..../.#.#.../#...#../.....#./......#/.......", "ホ": "...#.../#######/...#.../.#.#.#./#..#..#/...#.../..##...",
	"マ": "#######/......#/.....#./#...#../.#.#.../..#..../...#...", "ミ": ".###.../....##./.###.../....##./###..../...###./......#",
	"ム": "...#.../...#.../..#..../..#..#./.#....#/.######/#.....#", "メ": "......#/.....#./.##..#./...##../...##../..#..#./##.....",
	"モ": ".#####./...#.../#######/...#.../...#.../...#.../....###", "ヤ": ".#...../.#..###/####..#/.#...#./..#..../..#..../...#...",
	"ユ": "......./.####../....#../....#../....#../#######/.......", "ヨ": "######./.....#./.....#./######./.....#./.....#./######.",
	"ラ": ".#####./......./#######/......#/.....#./....#../.###...", "リ": ".#...#./.#...#./.#...#./.#...#./.....#./....#../..##...",
	"ル": "..#.#../..#.#../..#.#../..#.#../..#.#.#/.#..##./#...#..", "レ": "#....../#....../#....../#.....#/#....#./#..##../###....",
	"ロ": "#######/#.....#/#.....#/#.....#/#.....#/#.....#/#######", "ワ": "#######/#.....#/#.....#/......#/.....#./....#../..##...",
	"ン": "##...../..#...#/......#/.....#./....#../..##.../##.....", "゛": "#.#..../.#.#.../......./......./......./......./.......",
	"゜": ".#...../#.#..../.#...../......./......./......./.......",
}
# An accent takes the two rows above, and the letter keeps these five of its own.
KEPT = {"A": (0, 1, 2, 4, 5), "E": (0, 1, 3, 5, 6), "I": (1, 2, 3, 4, 6), "N": (0, 1, 2, 3, 4), "O": (0, 1, 2, 5, 6), "U": (0, 1, 2, 3, 6)}
ACCENTS = {"\u0300": (0x08, 0x10), "\u0301": (0x20, 0x10), "\u0302": (0x18, 0x24), "\u0303": (0x4C, 0x32), "\u0308": (0x24, 0)}


def font():
	"""font.c's: 8 bytes a character, the left dot in bit 0."""
	rows = re.findall(r"\{((?: 0x[0-9A-F]{2},){8}) \}", (Path(__file__).resolve().parent.parent / "src" / "font.c").read_text(encoding="ascii"))
	return {chr(32 + i): bytes(int(v, 16) for v in re.findall("0x(..)", row)) for i, row in enumerate(rows)}


def glyph(c, letters):
	if c in GLYPHS:
		rows = GLYPHS[c].split("/")
		return bytes(sum(1 << x for x, dot in enumerate(row) if dot == "#") for row in rows).ljust(8, b"\0")
	if c in "¡¿":
		upright = letters["!" if c == "¡" else "?"][:7]
		return bytes(int(f"{row:08b}"[::-1], 2) >> 1 for row in reversed(upright)) + b"\0"
	letter, mark = unicodedata.normalize("NFD", c)
	if c == "Ç":
		rows = letters["C"]
		return bytes([*(rows[i] for i in (0, 1, 2, 4, 5, 6)), 0x10, 0x0C])
	return bytes(ACCENTS[mark]) + bytes(letters[letter][i] for i in KEPT[letter]) + b"\0"


CODE = {c: FIRST + i for i, c in enumerate(LATIN)} | {c: KANA_FIRST + i for i, c in enumerate(KANA)}
NAMED = {code: c for c, code in CODE.items()}


def encoded(text):
	"""A voiced kana is two characters, as in JIS X 0201."""
	out = bytearray()
	for c in text:
		for part in [c] if c in CODE or " " <= c < "\x7f" else unicodedata.normalize("NFD", c).replace("\u3099", "゛").replace("\u309a", "゜"):
			out.append(CODE.get(part) or part.encode("ascii")[0])
	return bytes(out)


def decoded(data):
	return "".join(NAMED.get(b, chr(b)) for b in data)


def rows():
	"""(the cells there are, the six texts)"""
	out = []
	for line in TABLE.strip().splitlines():
		most, *texts = (part.strip() for part in line.split(" | "))
		assert len(texts) == len(LANGUAGES), line
		texts = [t[1:-1] if t[0] == '"' else t for t in texts]
		for t in texts[1:]:
			assert len(encoded(t)) <= int(most), f"{t}: {len(encoded(t))} cells, and there are {most}"
		out.append((int(most), texts))
	return out


def hashed(text):
	h = 5381
	for b in text.encode("ascii"):
		h = (h * 33 ^ b) & 0xFFFFFFFF
	return h


def made():
	"""96 characters; how many texts, a long; each one's hash, in order, and the five places of its texts, from the start of this
	file, two bytes each and two of nothing; the texts, each with its 0."""
	letters = font()
	glyphs = b"".join(glyph(NAMED[code], letters) if code in NAMED else bytes(8) for code in range(FIRST, FIRST + CODES))
	table = sorted((hashed(texts[0]), texts) for _, texts in rows())
	assert len({h for h, _ in table}) == len(table), "two texts with one hash"
	heads, words, at = b"", bytearray(), {}
	start = len(glyphs) + 4 + len(table) * 16
	for h, texts in table:
		places = []
		for t in map(encoded, texts[1:]):
			if t not in at:
				at[t] = start + len(words)
				words += t + b"\0"
			places.append(at[t])
		heads += h.to_bytes(4, "big") + b"".join(p.to_bytes(2, "big") for p in places) + b"\0\0"
	return glyphs + len(table).to_bytes(4, "big") + heads + bytes(words)


def build(out):
	(Path(out) / "texts.bin").write_bytes(made())


if __name__ == "__main__":
	build(sys.argv[1])
