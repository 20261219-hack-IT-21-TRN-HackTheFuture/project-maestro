# MAESTRO — Guida Semplicissima: Come Funziona Tutto & Come Rispondere alla Giuria

> Questa guida spiega **in parole semplicissime** come funziona il nostro sistema di doppia sicurezza (*Double Safety*) per il braccio robotico KUKA **LBR iisy 6 R1300**, come passare i file al tecnico per iniettarli sul robot reale via chiavetta USB, e come rispondere senza paura a qualsiasi domanda della giuria.

---

## 1. Che cosa abbiamo costruito (spiegato in 30 secondi)

Immagina un braccio robotico in un laboratorio o magazzino che prende e sposta provette in continuo. Un operatore umano lavora vicino al braccio e a un certo punto infila la mano nella zona delle provette.

Con **Maestro**, abbiamo costruito una **doppia protezione (Double Safety)** pensata per lavorare in Europa rispettando il nuovo **Regolamento Macchine UE 2023/1230** (obbligatorio dal **20 gennaio 2027**, tra 32 giorni):

1. **Livello 1 — Gli "Occhi" (Stop SENZA contatto):**
   - Una o più telecamere (la webcam del PC e/o i nostri smartphone puntati sull'area di lavoro) guardano costantemente la zona delle provette.
   - Un modello di visione artificiale (**Google MediaPipe HandLandmarker**) riconosce le mani umane in tempo reale a **~30 FPS** con una **tripla protezione anti-falsi positivi** (confidenza minima 72%, ignora chi passa lontano sullo sfondo, richiede 3 frame consecutivi ≈ 90 ms prima di scattare).
   - Ci sono **due zone**:
     - **Zona Gialla (Avvicinamento):** la mano si sta avvicinando → Maestro registra un avviso silenzioso ma **non sveglia il supervisore**.
     - **Zona Rossa (Stop immediato):** la mano entra nell'area delle provette → Maestro **congela il braccio istantaneamente PRIMA che il robot tocchi la mano**.
2. **Livello 2 — I "Riflessi" del Robot (Stop al contatto fisico — Hardware certificato):**
   - Anche se una telecamera si spegnesse o venisse coperta, il braccio **KUKA LBR iisy 6 R1300** ha **6 sensori di coppia certificati dentro i giunti** (`CollMon` / `CollDetect_UserAction`).
   - Noi **non modifichiamo mai il PLC di sicurezza interno di KUKA**: se qualcuno tocca il braccio, il robot si ferma comunque fisicamente grazie alla sua certificazione industriale.

---

## 2. Perché questo si collega a "Many Robots, One Human" (Maestro)?

Un solo supervisore che controlla 100 robot di notte **non può ricevere 1.000 notifiche inutili** ogni volta che un operaio passa un attimo vicino a una macchina. Ecco la regola intelligente di Maestro:
- **Passaggio breve (< 5,5 secondi):** la mano entra → il cobot si ferma subito → la mano esce → dopo **1,5 secondi** di zona libera il cobot **riparte da solo** (*Local Safe Recovery*). **Il supervisore NON viene disturbato.**
- **Blocco prolungato (≥ 5,5 secondi) o ripetuto (≥ 5 volte in 30s):** qualcosa non va davvero! Maestro **blocca la ripartenza automatica** e manda **UN SOLO alert raggruppato** alla Dashboard Maestro (`http://127.0.0.1:8000`).
- **Sblocco sicuro a norma UE (§3.2.4):** dalla Dashboard, il supervisore deve spuntare la verifica visiva (*"Confermo che l'area è libera dalla telecamera"*) e cliccare **`SAFE RESUME`**. Ogni comando remoto non consentito (es. forzare la velocità al 200%) viene **bloccato in rosso** dal sistema.
- **Scatola Nera anti-manomissione (UE §1.1.9 & §1.2.1):** ogni stop, ripartenza e decisione viene salvata in un registro con **catena crittografica SHA-256** (come una mini-blockchain locale): se qualcuno provasse a modificare un log dopo un incidente, il pulsante **`Verify SHA-256 Chain`** scoprirebbe subito la manomissione!

---

## 3. Come funziona il collegamento con `iiQWorks.Sim` oggi vs. il Robot Reale

### Oggi in demo (su PC — `iiQWorks.Sim Basic 1.4`)
- Usiamo il **controller virtuale ufficiale KUKA KRC5 (`KSS 9.4.0`)** dentro `iiQWorks.Sim`, con lo stesso identico programma provette (`Main` / `DEMO_FIALETTE`) e la pinza Zimmer del braccio vero in sala.
- Siccome la licenza *Basic 1.4* non ha il modulo a pagamento OPC UA e oggi non abbiamo il cavo Ethernet, il nostro script Python (`IIQWorksClickBridge`) si collega al pulsante Play/Pause del simulatore in modo **asincrono** (in un thread separato, quindi zero lag sul video) e blocca il braccio in <100 ms appena vede la mano.

### Come passare i file al tecnico per iniettarli sul Robot Reale via USB
Abbiamo già estratto i file veri direttamente dal progetto KUKA `KSS_9.4.0_LBRiisy6_zimmer.vcmx` e preparato la cartella pronta nella repository:

📁 **`robot-export/MAESTRO_READY_FOR_USB/`** contiene 2 file pronti da mettere su chiavetta USB:
1. **`MAESTRO_DEMO_FIALETTE.src`** → è il **vero programma delle fialette/provette** del robot in sala (con tutti i suoi punti originali e i comandi reali della pinza Zimmer `Sio_SetStateAndCheck`), a cui abbiamo aggiunto dentro `;FOLD USER INI` il nostro interruttore di emergenza contactless:
   ```krl
   GLOBAL INTERRUPT DECL 10 WHEN $IN[1] == TRUE DO MAESTRO_HAND_HOLD()
   INTERRUPT ON 10
   ```
   Quando il PC di Maestro (via OPC UA o ingresso digitale `$IN[1]`) vede una mano e mette `$IN[1] = TRUE`, il robot esegue subito **`BRAKE F`** (frenata immediata controllata lungo la traiettoria) e aspetta fermo finché `$IN[1]` non torna `FALSE`!
2. **`MAESTRO_DEMO_FIALETTE.dat`** → contiene tutte le coordinate esatte dei punti delle provette abbinate al file `.src` (su KUKA i file `.src` e `.dat` vanno **sempre insieme in coppia con lo stesso nome**!).

*(Nella cartella `robot-export/original/` ci sono anche i file originali intatti del progetto, incluso `global_points.dat`, nel caso il tecnico voglia confrontarli.)*

**Cosa deve fare il tecnico KUKA in 60 secondi:**
1. Copiare `MAESTRO_DEMO_FIALETTE.src` e `MAESTRO_DEMO_FIALETTE.dat` su una chiavetta USB (FAT32).
2. Inserire la chiavetta nello SmartPAD Pro o nel controller KR C5 micro, entrare come *Expert*, e copiare entrambi i file in `KRC:\R1\Program\`.
3. Mappare il segnale esterno di Maestro su `$IN[1]` (oppure qualsiasi ingresso libero `$IN[x]`) → selezionare `MAESTRO_DEMO_FIALETTE` → testare in modalità **T1**!

---

## 4. Come rispondere alla Giuria (Domande Difficili & Risposte Pronte!)

Ecco le 7 domande più probabili durante i 2:30 minuti di Q&A e esattamente cosa rispondere senza mai andare in difficoltà:

### D1: *"Perché avete girato sul simulatore invece che sul braccio fisico vero?"*
> **Risposta:** *"Oggi non avevamo adattatori/cavo Ethernet sui nostri laptop per collegarci alla porta KLI del controller fisico. Però non abbiamo usato un simulatore generico: stiamo girando sul **controller virtuale ufficiale KUKA KRC5 (`KSS 9.4.0`)** con lo stesso programma provette del robot in sala, e abbiamo già estratto e preparato i file KRL pronti per la chiavetta USB (`MAESTRO_DEMO_FIALETTE.src/.dat`) con l'interrupt `BRAKE F` su `$IN[1]` pronto per il deploy immediato sul braccio fisico."*

### D2: *"Ma una webcam con AI non è certificata per la sicurezza industriale! Come fate con le leggi europee?"*
> **Risposta (KILLER!):** *"Esatto, ed è proprio il punto forte della nostra architettura! La webcam + MediaPipe **non sostituisce** mai la sicurezza certificata: fa da **Livello 1 (pre-stop operativo contactless)** per fermare il braccio prima ancora del contatto e registrare gli eventi. Il **Livello 2** resta al 100% il **controller di sicurezza certificato KUKA con i 6 sensori di coppia (`CollMon`, PL d / Cat. 3)**, che noi **non tocchiamo mai**. Così evitiamo l'**Articolo 18 del Regolamento UE 2023/1230** (modifica sostanziale): nessuno deve ricertificare CE il robot!"*

### D3: *"Come fa a non fermarsi ogni secondo se qualcuno passa dietro in laboratorio/magazzino?"*
> **Risposta:** *"Abbiamo 3 filtri reali: (1) soglia di confidenza alta al 72%, (2) filtro di dimensione minima che ignora mani o persone lontane sullo sfondo, e (3) conferma su 3 frame consecutivi (~60–90 millisecondi). Una volta confermata una mano reale, **anche una sola punta di dito** che supera il bordo della zona rossa ferma subito il braccio!"*

### D4: *"Come funziona in concreto l'interruzione sul braccio vero (`$IN[1]` e `BRAKE F`)?"*
> **Risposta:** *"Nel linguaggio KUKA (KRL) abbiamo inserito un `INTERRUPT` globale: il robot fa normalmente il suo ciclo di raccolta provette, ma un ascoltatore interno controlla l'ingresso `$IN[1]` a ogni millisecondo. Appena la nostra telecamera vede una mano e accende `$IN[1]`, il robot chiama `BRAKE F` — che frena immediatamente lungo la traiettoria senza deviare — e resta in attesa (`WAIT FOR $IN[1] == FALSE`) finché la mano non esce e Maestro autorizza la ripartenza."*

### D5: *"Perché un'azienda dovrebbe pagarvi per questo? Dov'è il guadagno economico?"*
> **Risposta:** *"Tre motivi concreti: (1) **Riduce costi di personale (OPEX)**: 1 supervisore gestisce fino a 100 robot perché i passaggi brevi si risolvono da soli senza falsi allarmi; (2) **Evita fermi impianto e rotture**: fermare prima del contatto evita provette rotte, collisioni e fermo linea; (3) **Accelera la conformità UE 2027**: tra 32 giorni (20 gennaio 2027) entra in vigore il Regolamento Macchine UE 2023/1230 — invece di scrivere software custom per ogni marca di robot, un integratore installa Maestro sopra qualsiasi flotta e ottiene subito supervisione §3.2.4 e registro audit SHA-256 §1.1.9/§1.2.1."*

### D6: *"E se un hacker o un dipendente altera i log dopo un incidente?"*
> **Risposta:** *"Ogni evento nel registro di Maestro è collegato al precedente tramite hash **SHA-256** (come una catena crittografica, allineata all'Allegato III §1.1.9 *Protection against corruption*). Se modifichi anche una sola virgola di un evento passato, il nostro pulsante `Verify SHA-256 Chain` rileva all'istante l'esatto numero di sequenza manomesso."*

### D7: *"Quali modelli AI avete usato?"* *(Domanda obbligatoria da Regolamento §7!)*
> **Risposta:** *"A runtime usiamo **Google MediaPipe HandLandmarker** (`float16`, in locale su CPU senza dipendenza da internet/cloud per latenza minima) con padding del 42%, fallback a 90° e barriera ottica virtuale ISO 13855 (`[B]`). Per lo sviluppo, la ricerca normativa UE e lo scaffolding del codice abbiamo usato **Gemini**, **Claude** e **Codex**."*

---

## 5. Copione Lampo per il Pitch Finale (4:00 minuti esatti!)

- **0:00–0:40 — Problema & Urgenza UE (32 giorni!):**
  *"Di notte 100 robot lavorano con 1 solo supervisore. Tra **32 giorni** (20 gennaio 2027) entra in vigore senza proroghe il **Regolamento Macchine UE 2023/1230** (§3.2.4 supervisione umana + §1.1.9/§1.2.1 log anti-manomissione). Oggi o il supervisore affoga nei falsi allarmi, oppure l'integratore rischia la ricertificazione CE (Art. 18)."*
- **0:40–1:30 — Architettura Maestro (Many Robots, One Human + Double Safety):**
  *"Maestro orchestra la flotta e aggiunge una **Doppia Sicurezza** sopra qualsiasi robot senza mai toccarne il PLC certificato: Livello 1 = visione locale multi-camera (smartphone/PC) con stop **prima del contatto** + Barriera Ottica virtuale ISO 13855; Livello 2 = sensori di coppia certificati KUKA (`CollMon`) intoccati → **zero Art. 18**."*
- **1:30–2:50 — DEMO LIVE (Mano → Stop Istantaneo + Dashboard Maestro!):**
  1. Mostrate il cobot `LBR iisy 6` (`DEMO_FIALETTE`) in movimento.
  2. **Passaggio breve (2s):** mettete la mano davanti allo smartphone → il robot si blocca all'istante prima del contatto → togliete la mano → dopo 1,5s **riparte da solo** (*Local Safe Recovery*, zero spam al supervisore!).
  3. **Blocco lungo (6s):** tenete la mano → Maestro **blocca la ripartenza** e manda **1 solo alert raggruppato** sulla Dashboard (`http://127.0.0.1:8000`) → spuntate *EU §3.2.4 Visibility Check* → **`SAFE RESUME`** → cliccate **`Test Forbidden Override`** (blocco rosso!) + **`Verify SHA-256 Chain`**!
- **2:50–3:35 — Numeri Veri Misurati (`PITCH_METRICS.md`):**
  *"Nei nostri test reali su KUKA KRC5: **−78,3% di interruzioni al supervisore** (da 23 eventi grezzi a 5 escalation), **70,6% di auto-riprese locali**, **31,7 ms** di latenza in locale su CPU (**3×–5× più veloce** di un umano sul fungo E-Stop, fermando il braccio in ~2 cm a 0,25 m/s), **45/45 log SHA-256 verificati**, e file KRL (`MAESTRO_DEMO_FIALETTE.src/.dat`) già pronti per il deploy sul braccio fisico."*
- **3:35–4:00 — Business & Dichiarazione AI:**
  *"B2B SaaS per robot/mese venduto tramite integratori europei che dal 20 gennaio 2027 devono consegnare flotte conformi senza costi di ricertificazione. Modelli AI dichiarati: MediaPipe HandLandmarker in locale; Gemini, Claude e Codex per sviluppo e ricerca."*

