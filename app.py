from flask import Flask, render_template_string, request
from markupsafe import Markup
import re
import random
import colorsys

app = Flask(__name__)

# --- Configuration du Fichier de Données ---
BAIROCH_FILE = 'link_bairoch.txt'

# IUPAC codes dictionary (inchangé)
iupac_codes = {
    'A': 'A', 'T': 'T', 'C': 'C', 'G': 'G',
    'R': '[AG]', 'Y': '[CT]', 'S': '[CG]', 'W': '[AT]',
    'K': '[GT]', 'M': '[AC]', 'B': '[CGT]', 'D': '[AGT]',
    'H': '[ACT]', 'V': '[ACG]', 'N': '[ACGT]'
}


def iupac_to_regex(sequence):
    """Converts an IUPAC sequence (with or without ^) to a regex pattern for searching."""
    if not sequence:
        return ""
    regex_parts = []
    search_sequence = sequence.replace('^', '')
    for base in search_sequence:
        if base in iupac_codes:
            regex_parts.append(iupac_codes[base])
        else:
            regex_parts.append(re.escape(base))
    return ''.join(regex_parts)


# --- FONCTIONS DE CHARGEMENT DE DONNÉES (Format Bairoch) ---

def process_and_add_entry(entry, data_list):
    """
    Logique pour extraire et formater les champs du format Bairoch
    en utilisant les clés du script original (name, sequence, organism, type).
    """

    if not entry.get('ID') or not entry.get('RS'):
        return

    et_field = entry.get('ET', '')
    activity_type = 'Restriction (Non-Spécifié)'

    if et_field.startswith('R'):
        activity_type = 'Restriction'

    elif et_field.startswith('M'):
        methylation_info = ''
        if entry.get('MS'):
            match = re.search(r'\((.+?)\)', entry['MS'])
            if match:
                methylation_info = f"({match.group(1)})"

        activity_type = f"Methylation {methylation_info}" if methylation_info else 'Methylation'

    elif et_field.startswith('IE'):
        activity_type = 'Restriction (Non-Spécifié)'

    data_list.append({
        'name': entry['ID'],
        'sequence': entry['RS'],
        'organism': entry['OS'],
        'type': activity_type
    })


def load_rebase_data_from_bairoch(file_path):
    """Charge et parse le fichier Bairoch."""
    data = []
    entry = {}

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                tag = line[:4].strip()
                content = line[4:].strip()

                if tag == 'ID':
                    if entry:
                        process_and_add_entry(entry, data)
                    entry = {'ID': content, 'OS': '', 'ET': '', 'RS': '', 'MS': ''}

                elif tag == '//':
                    if entry:
                        process_and_add_entry(entry, data)
                    entry = {}

                elif tag in ['OS', 'ET', 'RS', 'MS'] and entry:
                    if tag == 'RS':
                        entry['RS'] = content.split(',')[0].strip()
                    elif tag == 'OS':
                        entry['OS'] = content
                    elif tag == 'ET':
                        entry['ET'] = content
                    elif tag == 'MS':
                        entry['MS'] = content

            if entry:
                process_and_add_entry(entry, data)

    except FileNotFoundError:
        print(f"Error: Bairoch file '{file_path}' not found.")
        return []

    return data


# --- CHARGEMENT DE LA BASE DE DONNÉES ---
enzymes = load_rebase_data_from_bairoch(BAIROCH_FILE)

# --- Data Preparation (inchangé) ---
organisms = sorted(set(e.get('organism', 'Unknown') for e in enzymes))


def generate_light_color():
    h = random.random()
    s = 0.5 + random.random() * 0.3
    v = 0.85 + random.random() * 0.1
    rgb = colorsys.hsv_to_rgb(h, s, v)
    return f"#{int(rgb[0] * 255):02x}{int(rgb[1] * 255):02x}{int(rgb[2] * 255):02x}"


enzyme_colors = {enzyme['name']: generate_light_color() for enzyme in enzymes}


def get_selected_enzymes_from_organisms(selected_organisms):
    if not selected_organisms:
        return []

    if "ALL_ORG" in selected_organisms:
        return enzymes

    return [e for e in enzymes if e.get('organism') in selected_organisms]


@app.route('/', methods=['GET'])
def form():
    selected_organisms = request.args.getlist('organisms')

    if not organisms:
        selected_organisms_display = ["No organism found"]
        organism_enzymes = []
    else:
        # Ne pas forcer la sélection du premier organisme

        # Préparer la liste d'affichage pour les organismes sélectionnés
        if "ALL_ORG" in selected_organisms:
            selected_organisms_display = ["ALL_ORG"]
        else:
            selected_organisms_display = [org for org in selected_organisms if org != "ALL_ORG" and org in organisms]

        organism_enzymes = get_selected_enzymes_from_organisms(selected_organisms_display)

    return render_template_string('''
        <!DOCTYPE html>
        <html>
        <head>
            <title>Restriction Site Analysis</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 20px; }
                .sequence-container { 
                    font-family: monospace; 
                    font-size: 1.2em; 
                    margin: 20px 0; 
                    line-height: 1.8em; 
                    white-space: pre-wrap; 
                    word-break: break-all;
                }
                .site { position: relative; text-decoration: none; cursor: pointer; }
                .site:hover { border-bottom: none !important; }
                .methylation-site { border: 2px dashed #999; padding: 1px 0; margin: 0 -1px; } 
                .tooltip { visibility: hidden; position: absolute; bottom: 100%; left: 50%; transform: translateX(-50%); background-color: #333; color: white; padding: 5px 10px; border-radius: 4px; font-size: 0.9em; white-space: nowrap; z-index: 100; margin-bottom: 5px; box-shadow: 0 4px 8px rgba(0,0,0,0.4); }
                .site:hover .tooltip { visibility: visible; }
                table { border-collapse: collapse; width: 100%; margin-top: 20px; }

                /* Amélioration de la lisibilité des tableaux */
                th, td { 
                    border: 1px solid #e0e0e0; 
                    padding: 10px 8px; 
                    text-align: left; 
                }

                /* Styles de tri */
                th { 
                    background-color: #f2f2f2; 
                    cursor: pointer; 
                    user-select: none; 
                    position: relative; 
                    padding-right: 30px; 
                }
                th:hover { background-color: #ddd; }

                /* Correction des flèches : double backslash pour Unicode (FIX DÉFINITIF) */
                th:after {
                    content: ' \\25BC'; 
                    font-size: 0.8em; 
                    color: #aaa; 
                    margin-left: 5px;
                }

                /* Indicateurs de tri actifs (couleur noire pour l'état actif) */
                .asc:after { 
                    content: ' \\25B2'; 
                    color: #000; 
                }
                .desc:after { 
                    content: ' \\25BC'; 
                    color: #000; 
                }

                .color-box { display: inline-block; width: 12px; height: 12px; margin-right: 5px; vertical-align: middle; border: 1px solid #ccc; }
                select[multiple] { height: 150px; }
                .section-header { margin-top: 20px; border-bottom: 1px solid #ccc; padding-bottom: 5px; }
            </style>

            <script>
                // 1. Logique de transfert d'options entre les deux boîtes
                function moveOptions(fromId, toId) {
                    const fromSelect = document.getElementById(fromId);
                    const toSelect = document.getElementById(toId);
                    const selectedOptions = Array.from(fromSelect.selectedOptions);

                    if (selectedOptions.length === 0) {
                        return;
                    }

                    const allOrgOptionSelected = document.getElementById('allOrgOptionSelected');


                    selectedOptions.forEach(option => {
                        toSelect.appendChild(option);
                    });

                    // --- Gestion du conflit ALL_ORG ---
                    if (toId === 'selectedOrganisms') {
                        // Si on déplace ALL_ORG vers la sélection, on déplace tous les autres vers disponibles
                        if (selectedOptions.some(opt => opt.value === 'ALL_ORG')) {
                            Array.from(toSelect.options).filter(opt => opt.value !== 'ALL_ORG').forEach(opt => fromSelect.appendChild(opt));
                        } 
                        // Si on déplace des organismes spécifiques vers la sélection et que ALL_ORG s'y trouve, on déplace ALL_ORG vers disponible
                        else if (allOrgOptionSelected && allOrgOptionSelected.parentElement === toSelect) {
                            toSelect.removeChild(allOrgOptionSelected);
                            fromSelect.appendChild(allOrgOptionSelected);
                        }
                    } else if (toId === 'availableOrganisms') {
                        // Si on déplace des organismes spécifiques vers les disponibles et que ALL_ORG est dans la sélection, on déplace ALL_ORG aussi
                        if (allOrgOptionSelected && allOrgOptionSelected.parentElement === fromSelect) {
                             fromSelect.removeChild(allOrgOptionSelected);
                             toSelect.appendChild(allOrgOptionSelected);
                        }
                    }
                    // --- Fin de Gestion du conflit ALL_ORG ---

                    // On trie les listes après le déplacement pour la lisibilité
                    sortSelectOptions(fromSelect);
                    sortSelectOptions(toSelect);

                    // Déclenche la mise à jour des enzymes (rechargement de la page)
                    updateEnzymeList();
                }

                function sortSelectOptions(selectElement) {
                    const options = Array.from(selectElement.options);

                    // Trouver et retirer l'option ALL_ORG pour le tri
                    const allOrg = options.find(opt => opt.value === 'ALL_ORG');
                    const sortedOptions = options.filter(opt => opt.value !== 'ALL_ORG').sort((a, b) => a.text.localeCompare(b.text));

                    // Vider et reconstruire
                    selectElement.innerHTML = '';

                    // Remettre l'option ALL_ORG en premier si elle était présente
                    if (allOrg) {
                        selectElement.appendChild(allOrg);
                    }

                    sortedOptions.forEach(option => selectElement.appendChild(option));
                }

                // 2. Fonction pour déclencher la mise à jour des enzymes (recharge la page)
                function updateEnzymeList() {
                    const select = document.getElementById('selectedOrganisms');

                    // Sélectionner toutes les options dans la boîte cible pour les envoyer dans l'URL
                    const selectedOptions = Array.from(select.options).map(option => {
                        option.selected = true;
                        return option.value;
                    });

                    const query = selectedOptions.map(org => 'organisms=' + encodeURIComponent(org)).join('&');
                    window.location.href = '/?' + query;
                }

                // 3. Assure la sélection au POST pour l'analyse
                document.addEventListener('DOMContentLoaded', () => {
                    // Initialiser le tri des listes disponibles et sélectionnées
                    sortSelectOptions(document.getElementById('availableOrganisms'));
                    sortSelectOptions(document.getElementById('selectedOrganisms'));

                    // Assurer que les options sélectionnées sont bien envoyées lors du POST
                    const form = document.querySelector('form[action="/analyze"]');
                    if (form) {
                        form.addEventListener('submit', function() {
                            const selectedSelect = document.getElementById('selectedOrganisms');
                            Array.from(selectedSelect.options).forEach(option => {
                                option.selected = true;
                            });
                        });
                    }
                });
            </script>
        </head>
        <body>
            <h1>Restriction Site Analysis</h1>
            {% if organisms %}
            <form method="POST" action="/analyze">

                <h2 class="section-header">1. Select Organism(s)</h2>

                <div style="display: flex; align-items: flex-start; gap: 20px;">
                    <div>
                        <label>Organismes Disponibles :</label><br>
                        <select id="availableOrganisms" multiple size="10" style="width: 300px;">
                            {% if "ALL_ORG" not in selected_organisms_display %}
                                <option value="ALL_ORG" id="allOrgOption">-- Tous les Organismes --</option>
                            {% endif %}
                            {% for org in organisms %}
                                {% if org not in selected_organisms_display and org != "ALL_ORG" %}
                                    <option value="{{ org }}">{{ org }}</option>
                                {% endif %}
                            {% endfor %}
                        </select>
                    </div>

                    <div style="display: flex; flex-direction: column; gap: 10px; margin-top: 25px;">
                        <button type="button" onclick="moveOptions('availableOrganisms', 'selectedOrganisms')" style="width: 50px;">&gt;&gt;</button>
                        <button type="button" onclick="moveOptions('selectedOrganisms', 'availableOrganisms')" style="width: 50px;">&lt;&lt;</button>
                    </div>

                    <div>
                        <label>Organismes Sélectionnés ({{ selected_organisms_display|length }}):</label><br>
                        <select id="selectedOrganisms" name="organisms" multiple size="10" style="width: 300px;">
                            {% if "ALL_ORG" in selected_organisms_display %}
                                <option value="ALL_ORG" id="allOrgOptionSelected" selected>-- Tous les Organismes --</option>
                            {% endif %}
                            {% for org in organisms %}
                                {% if org in selected_organisms_display and org != "ALL_ORG" %}
                                    <option value="{{ org }}" selected>{{ org }}</option>
                                {% endif %}
                            {% endfor %}
                        </select>
                    </div>
                </div>

                <h2 class="section-header">2. Select Enzymes ({{ organism_enzymes|length }} found)</h2>
                {% if organism_enzymes %}
                    <p>Select enzymes from the chosen organism(s):</p>
                    <div style="max-height: 200px; overflow-y: auto; border: 1px solid #ddd; padding: 10px;">
                        {% for enzyme in organism_enzymes %}
                            <label>
                                <input type="checkbox" name="enzymes" value="{{ enzyme.name }}" checked>
                                ({{ enzyme.name }}) ({{ enzyme.sequence }}) [{{ enzyme.type }}]
                            </label><br>
                        {% endfor %}
                    </div>
                {% else %}
                    <p>No enzymes found for the selected organism(s).</p>
                {% endif %}

                <h2 class="section-header">3. Add Custom Site (Optional)</h2>
                <label for="custom_site">Custom IUPAC Sequence (e.g., GAATTC^ for restriction, GATC for methylation):</label><br>
                <input type="text" id="custom_site" name="custom_site" placeholder="e.g., GAATTC^" style="width: 300px;"><br>
                <label>Custom Site Type:</label>
                <select name="custom_type">
                    <option value="Restriction">Restriction</option>
                    <option value="Methylation">Methylation</option>
                </select>

                <h2 class="section-header">4. Enter DNA Sequence</h2>
                <label>DNA Sequence (5' → 3') :</label><br>
                <textarea name="dna_sequence" rows="5" cols="50" required></textarea><br><br>

                <button type="submit">Analyze</button>
            </form>
            {% else %}
                <p>No enzyme data loaded. Please check the 'link_bairoch.txt' file.</p>
            {% endif %}
        </body>
        </html>
    ''', organisms=organisms, selected_organisms_display=selected_organisms_display, organism_enzymes=organism_enzymes)


@app.route('/analyze', methods=['POST'])
def analyze():
    selected_enzymes_names = request.form.getlist('enzymes')
    custom_site_input = request.form.get('custom_site', '').upper().replace(' ', '').replace('\n', '')
    custom_type = request.form.get('custom_type', 'Restriction')
    dna_sequence = request.form.get('dna_sequence', '').upper().replace(' ', '').replace('\n', '')

    enzyme_details_map = {e['name']: e for e in enzymes}
    enzymes_to_analyze = [enzyme_details_map[name] for name in selected_enzymes_names if name in enzyme_details_map]

    # 2. Add custom site if provided and valid
    if custom_site_input:
        valid_iupac_pattern = r'^[ACTGRYWSKMBDHVNatgrYwskmbdhvn\^]+$'
        if re.match(valid_iupac_pattern, custom_site_input) and custom_site_input.count(
                '^') <= 1 and custom_site_input.replace('^', ''):
            custom_enzyme_name = f"Custom: {custom_site_input}"

            if custom_enzyme_name not in enzyme_colors:
                enzyme_colors[custom_enzyme_name] = generate_light_color()

            custom_enzyme = {
                'name': custom_enzyme_name,
                'sequence': custom_site_input,
                'organism': 'Custom',
                'type': custom_type
            }
            enzymes_to_analyze.append(custom_enzyme)
        else:
            pass

            # 3. Perform Analysis and separate results
    restriction_results = []
    methylation_results = []
    annotations = []

    for enzyme in enzymes_to_analyze:
        enzyme_name = enzyme['name']
        enzyme_sequence_with_cut = enzyme['sequence']
        organism_name = enzyme['organism']
        enzyme_type = enzyme['type']

        pattern = iupac_to_regex(enzyme_sequence_with_cut)

        if not pattern:
            continue

        try:
            regex_pattern = f"(?=({pattern}))"
            positions_found = []

            for match in re.finditer(regex_pattern, dna_sequence):
                start_pos = match.start(1)
                end_pos = match.end(1)

                annotations.append((start_pos, end_pos, enzyme_name, enzyme_sequence_with_cut, enzyme_type))
                positions_found.append(start_pos + 1)

            result_entry = (
                enzyme_name, enzyme_sequence_with_cut, positions_found, enzyme_colors[enzyme_name], organism_name)

            if 'Restriction' in enzyme_type:
                restriction_results.append(result_entry)
            elif 'Methylation' in enzyme_type:
                methylation_results.append(result_entry)

        except re.error as e:
            print(f"RegExp Error with {enzyme_name} ({enzyme_sequence_with_cut}): {e}")
            result_entry = (enzyme_name, enzyme_sequence_with_cut, [], enzyme_colors[enzyme_name], organism_name)
            if 'Restriction' in enzyme_type:
                restriction_results.append(result_entry)
            elif 'Methylation' in enzyme_type:
                methylation_results.append(result_entry)

    # 4. Prepare Annotated Sequence
    annotated_sequence_parts = []
    last_pos = 0

    sorted_annotations = sorted(annotations, key=lambda x: (x[0], x[1]))

    for start, end, enzyme_name, enzyme_sequence, enzyme_type in sorted_annotations:

        if last_pos < start:
            annotated_sequence_parts.append(('text', dna_sequence[last_pos:start]))

        if start >= last_pos:

            cut_pos_in_site = enzyme_sequence.find('^')

            cut_info = ''
            if 'Methylation' in enzyme_type:
                methylation_type = enzyme_type.replace('Methylation', '').strip()
                cut_info = f"Methylation Type: {methylation_type}"
            elif cut_pos_in_site != -1:
                cut_info = f"Cut Position: {start + cut_pos_in_site + 1}"
            else:
                cut_info = 'No cut site specified'

            tooltip_content = f"[{enzyme_type}] {enzyme_name}<br>{enzyme_sequence.replace('^', '↓')}<br>{cut_info}"

            base_class = 'site'
            style = f'background-color: {enzyme_colors[enzyme_name]};'

            if 'Methylation' in enzyme_type:
                base_class += ' methylation-site'

            span_tag = f'<span class="{base_class}" style="{style}"><span class="tooltip">{tooltip_content}</span>{dna_sequence[start:end]}</span>'
            annotated_sequence_parts.append(('site_html', span_tag))

            last_pos = end

    # 5. Add remaining sequence and prepare final output
    if last_pos < len(dna_sequence):
        annotated_sequence_parts.append(('text', dna_sequence[last_pos:]))

    html_parts = [content for part_type, content in annotated_sequence_parts]
    final_sequence = "".join(html_parts)

    # Découpage non-destructif pour la lisibilité
    spaced_parts = []

    def insert_spaces(text):
        return ' '.join(text[i:i + 10] for i in range(0, len(text), 10))

    for part_type, content in annotated_sequence_parts:
        if part_type == 'text':
            spaced_parts.append(insert_spaces(content))
        else:
            spaced_parts.append(content)

    annotated_sequence = Markup("".join(spaced_parts))

    return render_template_string('''
        <!DOCTYPE html>
        <html>
        <head>
            <title>Restriction Site Analysis Results</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 20px; }
                .sequence-container { 
                    font-family: monospace; 
                    font-size: 1.2em; 
                    margin: 20px 0; 
                    line-height: 1.8em; 
                    white-space: pre-wrap; 
                    word-break: break-all; 
                }
                .site { position: relative; text-decoration: none; cursor: pointer; }
                .site:hover { border-bottom: none !important; }
                .methylation-site { border: 2px dashed #999; padding: 1px 0; margin: 0 -1px; } 
                .tooltip { visibility: hidden; position: absolute; bottom: 100%; left: 50%; transform: translateX(-50%); background-color: #333; color: white; padding: 5px 10px; border-radius: 4px; font-size: 0.9em; white-space: nowrap; z-index: 100; margin-bottom: 5px; box-shadow: 0 4px 8px rgba(0,0,0,0.4); }
                .site:hover .tooltip { visibility: visible; }

                /* Table Styles */
                table { border-collapse: collapse; width: 100%; margin-top: 20px; }
                th, td { 
                    border: 1px solid #e0e0e0; 
                    padding: 10px 8px; 
                    text-align: left; 
                }

                /* Styles de tri */
                th { 
                    background-color: #f2f2f2; 
                    cursor: pointer; 
                    user-select: none; 
                    position: relative; 
                    padding-right: 30px; 
                }
                th:hover { background-color: #ddd; }

                /* Flèches de tri (Correction appliquée) */
                th:after {
                    content: ' \\25BC'; 
                    font-size: 0.8em; 
                    color: #aaa; 
                    margin-left: 5px;
                }

                /* Indicateurs de tri actifs */
                .asc:after { 
                    content: ' \\25B2'; 
                    color: #000; 
                }
                .desc:after { 
                    content: ' \\25BC'; 
                    color: #000; 
                }

                .color-box { display: inline-block; width: 12px; height: 12px; margin-right: 5px; vertical-align: middle; border: 1px solid #ccc; }
            </style>

            <script>
                // Fonction de tri générique pour les tableaux (inchangée)
                document.addEventListener('DOMContentLoaded', () => {
                    const getCellValue = (tr, idx) => {
                        const cell = tr.children[idx];
                        let value = cell.innerText || cell.textContent;

                        if (idx === 3 || idx === 4) {
                            if (idx === 3) {
                                const firstPosMatch = value.match(/^\s*(\d+)/);
                                return firstPosMatch ? parseInt(firstPosMatch[1]) : (value.toLowerCase() === 'none' ? Infinity : -Infinity);
                            }
                            return parseInt(value) || 0;
                        }

                        return value.toLowerCase();
                    };

                    const comparer = (idx, asc) => (a, b) => ((v1, v2) => 
                        v1 !== '' && v2 !== '' && !isNaN(v1) && !isNaN(v2) ? v1 - v2 : v1.toString().localeCompare(v2.toString())
                    )(getCellValue(asc ? a : b, idx), getCellValue(asc ? b : a, idx));

                    document.querySelectorAll('th').forEach(th => th.addEventListener('click', (() => {
                        const table = th.closest('table');
                        const tbody = table.querySelector('tbody');
                        const column = Array.from(th.parentNode.children).indexOf(th);

                        const asc = th.classList.contains('asc');

                        Array.from(th.parentNode.children).forEach(t => t.classList.remove('asc', 'desc'));

                        if (asc) {
                            th.classList.add('desc');
                        } else {
                            th.classList.add('asc');
                        }

                        Array.from(tbody.querySelectorAll('tr'))
                            .sort(comparer(column, asc))
                            .forEach(tr => tbody.appendChild(tr));
                    })));

                    const sortTablesInitially = (tableId) => {
                        const initialSortHeader = document.querySelector(`#${tableId} th:first-child`);
                        if (initialSortHeader) {
                            initialSortHeader.click();
                            initialSortHeader.click();
                        }
                    };

                    sortTablesInitially('restrictionTable');
                    sortTablesInitially('methylationTable');
                });
            </script>
        </head>
        <body>
            <h1>Restriction Site Analysis Results</h1>
            <p><strong>Query Sequence ({{ dna_sequence|length }} bases) :</strong></p>
            <div class="sequence-container">{{ annotated_sequence|safe }}</div>
            <hr>

            <h2>Restriction Map and Sites (Cutters / Non-Spécifiés)</h2>
            {% if restriction_results %}
            <table id="restrictionTable">
                <thead>
                    <tr>
                        <th>Enzyme</th>
                        <th>Recognition Sequence</th>
                        <th>Organism Source</th>
                        <th>Positions (Base 1, Start)</th>
                        <th>Number of Sites</th>
                    </tr>
                </thead>
                <tbody>
                    {% for name, seq, positions, color, organism in restriction_results %}
                    <tr>
                        <td>
                            <span class="color-box" style="background-color: {{ color }}; {% if 'Non-Spécifié' in name %}border: 1px dashed #f00;{% endif %}"></span>
                            {{ name }}
                        </td>
                        <td>{{ seq }}</td>
                        <td>{{ organism }}</td>
                        <td>{{ positions|join(', ') if positions else 'None' }}</td>
                        <td>{{ positions|length if positions else 0 }}</td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
            {% else %}
            <p>No restriction sites found for the selected enzymes.</p>
            {% endif %}

            <h2 style="margin-top: 40px;">Methylation Sites (Modifiers)</h2>
            {% if methylation_results %}
            <table id="methylationTable">
                <thead>
                    <tr>
                        <th>Enzyme</th>
                        <th>Recognition Sequence</th>
                        <th>Organism Source</th>
                        <th>Positions (Base 1, Start)</th>
                        <th>Number of Sites</th>
                    </tr>
                </thead>
                <tbody>
                    {% for name, seq, positions, color, organism in methylation_results %}
                    <tr>
                        <td>
                            <span class="color-box" style="background-color: {{ color }}; border: 2px dashed #999;"></span>
                            {{ name }}
                        </td>
                        <td>{{ seq }}</td>
                        <td>{{ organism }}</td>
                        <td>{{ positions|join(', ') if positions else 'None' }}</td>
                        <td>{{ positions|length if positions else 0 }}</td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
            {% else %}
            <p>No methylation sites found for the selected enzymes.</p>
            {% endif %}

            <p style="margin-top: 20px; font-size: 0.9em;">*Cliquez sur l'en-tête d'une colonne pour trier le tableau. La flèche grise indique que la colonne est cliquable.</p>
            <a href="/">Back</a>
        </body>
        </html>
    ''', annotated_sequence=annotated_sequence, restriction_results=restriction_results,
                                  methylation_results=methylation_results, dna_sequence=dna_sequence)


if __name__ == '__main__':
    print(f"Starting Flask app. Loaded {len(enzymes)} enzyme entries from {BAIROCH_FILE}.")
    app.run(debug=True)