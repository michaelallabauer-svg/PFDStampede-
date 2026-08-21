# PDF Stampede

Referenzimplementierung fuer ein ECM-Feature, mit dem Indexdaten und Grafiken direkt auf abgelegte PDF-Dokumente gestempelt werden koennen.

## Was das Beispiel abdeckt

- FastAPI-Endpunkt zum Rendern eines gestempelten PDFs
- Flexible Platzierung per `x`, `y`, `width`, `height`, `rotation`
- Benutzerfreundliche Seiten-Anker wie `top_left`, `top_center`, `bottom_right`
- Textstempel aus Indexdaten oder statischen Texten
- Grafikstempel mit frei definierter Position und Groesse
- Admin-Template-Editor mit REST-API und Preview-Workflow
- Drag-and-Drop-Positionierung von Stempeln auf der ersten PDF-Seite
- Lokales Speichern gestempelter PDFs fuer den PDF-Stamper
- SQLAlchemy-Modelle fuer persistierbare Stempelvorlagen

## Typischer Einsatz im ECM

1. Benutzer waehlt ein gespeichertes Dokument im ECM.
2. Backend laedt die Indexdaten des Dokuments aus PostgreSQL.
3. Backend laedt eine Stempelvorlage aus der Datenbank.
4. Backend rendert das PDF mit Text- und Bild-Overlays.
5. Ergebnis wird als neue Version abgelegt oder als Export bereitgestellt.

## Starten

```bash
pip install -e .
uvicorn app.main:app --reload
```

Der Editor ist danach unter `http://localhost:8000/admin/pdf-stamp-editor` erreichbar.

## PostgreSQL und Migrationen

1. `.env.example` nach `.env` kopieren und `DATABASE_URL` setzen.
2. Migrationen ausfuehren:

```bash
alembic upgrade head
```

Die API nutzt danach automatisch PostgreSQL ueber SQLAlchemy.

## Lokaler Demo-Modus ohne Datenbankzugang

Auf diesem Rechner ist aktuell bereits eine `.env` fuer Demo-Zwecke hinterlegt:

```bash
USE_IN_MEMORY_TEMPLATE_REPOSITORY=true
```

Damit kannst du dir den Editor und den kompletten Flow sofort ansehen, auch wenn die PostgreSQL-Zugangsdaten gerade nicht vorliegen. Fuer den produktiven Modus stellst du den Wert wieder auf `false` und setzt `DATABASE_URL`.

Gestempelte PDFs werden im Demo-Modus standardmaessig in `output/` gespeichert. Das Verzeichnis kann ueber `LOCAL_OUTPUT_DIR` angepasst werden.
Vorlagen werden im Demo-Modus standardmaessig in `data/templates.json` gespeichert. Der Pfad kann ueber `LOCAL_TEMPLATE_STORE_PATH` angepasst werden.

## Lokales Speichern im Editor

Im Editor kann ein gestempeltes PDF direkt serverseitig gespeichert werden:

1. Test-PDF waehlen
2. Vorlage konfigurieren oder laden
3. Optional einen Zielnamen eintragen
4. `Gestempeltes PDF lokal speichern` klicken

Die Anwendung legt die Datei anschliessend im konfigurierten Ausgabeordner ab und zeigt den absoluten Pfad im UI an.

## Interaktive Positionierung

Nach `Preview erzeugen` zeigt der Editor die erste gestempelte PDF-Seite als interaktive Vorschau. Jeder Stempel besitzt dort einen Ziehgriff. Wird er verschoben, aktualisiert der Editor die Offset-Werte `x` und `y` passend zum gewaehlten Seiten-Anker automatisch.

Die interaktive Vorschau dient dem Platzieren auf Seite eins. Mit `page_strategy` und `Seite` steuerst du weiterhin, auf welche weiteren Seiten ein Stempel angewendet wird.

## API-Beispiel

`POST /api/v1/pdf-stamps/render` als `multipart/form-data` mit:

- `pdf_file`: Ursprungs-PDF
- `payload`: JSON im Format von `PdfStampRequest`
- `stamp_images`: optionale Bilddateien; der Dateiname ohne Endung ist der `source_key`

Beispiel fuer `payload`:

```json
{
  "index_data": {
    "invoice_number": "RE-2026-0042",
    "customer_name": "Musterfirma GmbH",
    "archived_at": "2026-04-22"
  },
  "placements": [
    {
      "kind": "static_text",
      "static_value": "Archiviert:",
      "page_anchor": "top_left",
      "x": 40,
      "y": -40,
      "font_size": 10,
      "text_color": "#444444"
    },
    {
      "kind": "index_text",
      "source_key": "archived_at",
      "page_anchor": "top_left",
      "x": 100,
      "y": -40,
      "font_size": 10,
      "text_color": "#111111"
    },
    {
      "kind": "image",
      "source_key": "company_logo",
      "page_anchor": "top_right",
      "x": -140,
      "y": -55,
      "width": 120,
      "height": 45
    }
  ]
}
```

## Template-Editor API

Fuer die spaetere ECM-Admin-Integration gibt es eine klare REST-Schnittstelle:

- `GET /api/v1/pdf-stamp-templates`
- `POST /api/v1/pdf-stamp-templates`
- `GET /api/v1/pdf-stamp-templates/{template_id}`
- `PUT /api/v1/pdf-stamp-templates/{template_id}`
- `DELETE /api/v1/pdf-stamp-templates/{template_id}`
- `POST /api/v1/pdf-stamps/preview`
- `POST /api/v1/pdf-stamps/preview-page`
- `POST /api/v1/pdf-stamps/save-local`
- `POST /api/v1/pdf-stamps/persist-ecm`

Das mitgelieferte Admin-UI nutzt genau diese Endpunkte und kann spaeter 1:1 durch euer produktives Frontend ersetzt werden.
`page_strategy` wird im Preview bereits beruecksichtigt fuer `all`, `first` und `last`.
`save-local` speichert serverseitig ein neues gestempeltes PDF im lokalen Ausgabeordner. `persist-ecm` ist als ECM-Ready Vertrag vorbereitet und liefert aktuell bewusst `501 Not Implemented`, bis ein echter ECM-Adapter angeschlossen ist.

## Architekturhinweise fuer euer ECM

- Dokumente selbst sollten nicht in PostgreSQL gestempelt werden, sondern im Storage liegen bleiben.
- In PostgreSQL speichert ihr nur Vorlagen, Positionen, Versionen und die benoetigten Indexdaten.
- Empfehlenswert ist eine Tabelle fuer Vorlagen und eine Kindtabelle fuer einzelne Stempel-Elemente.
- Fuer Revisionssicherheit solltet ihr das gestempelte PDF als neue Dokumentversion speichern statt das Original zu ueberschreiben.
- Wenn der Stempel rechtlich relevant ist, trennt fachlich zwischen rein optischem Stempel und digitaler Signatur.
- Die aktuelle Implementierung nutzt bereits SQLAlchemy plus Alembic und ist auf PostgreSQL 16 ausgerichtet.
- Die Persistenz von gestempelten PDFs laeuft bereits ueber eine eigene Service-Schnittstelle, sodass spaeter statt Dateisystem eine ECM-Dokumentversion angebunden werden kann.

## Platzierung ohne absolute Koordinaten

Statt absolute PDF-Koordinaten zu erwarten, kann jedes Element an einem Seiten-Anker ausgerichtet werden:

- `top_left`, `top_center`, `top_right`
- `middle_left`, `center`, `middle_right`
- `bottom_left`, `bottom_center`, `bottom_right`

`x` und `y` sind dann nur noch Offsets relativ zu diesem Anker. Beispiel:

- `page_anchor = "top_left", x = 20, y = -20` bedeutet 20 Punkte vom linken Rand und 20 Punkte unterhalb der oberen Kante.
- `page_anchor = "bottom_right", x = -30, y = 30` bedeutet 30 Punkte links von der rechten unteren Ecke und 30 Punkte nach oben.
