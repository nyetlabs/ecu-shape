<?php
declare(strict_types=1);

$catalog = dirname(__DIR__) . '/catalog';
$kwpPath = $catalog . '/kwp-shape-catalog.tsv';
$flashPath = $catalog . '/flash-shape-catalog.tsv';

$svc = [
    'upload' => 'upload (0x35)',
    'programming' => 'programming (0x85)',
    'development' => 'development (0x86)',
    'checksum' => 'checksum (0xC5)',
];
$labels = [
    'connect' => 'Connect',
    'slow_01' => 'Slow 0x01',
    'slow_11' => 'Slow 0x11',
    'keys_11' => 'Slow 0x11 keys',
    'engine_running_slow_01' => 'Engine running, slow 0x01',
    'user_must_select_engine_stopped' => 'User must select, engine stopped',
    'user_must_select_engine_running' => 'User must select, engine running',
    'slow_fallback' => 'Slow fallback',
    'fast_fallback' => 'Fast fallback',
    'kernel_upload' => 'Kernel ' . $svc['upload'],
    'kernel_c5' => 'Kernel ' . $svc['checksum'],
    'kernel_lists_86' => 'Kernel lists ' . $svc['development'],
    'session_35' => 'Session ' . $svc['upload'],
    'session_c5' => 'Session ' . $svc['checksum'],
    'login_27' => 'Login 0x27',
    'immo_precondition' => 'Immo precondition',
    'session_85_immo' => 'Session ' . $svc['programming'],
    'session_86_immo' => 'Session ' . $svc['development'],
    'eeprom_from_0x30' => 'EEPROM from 0x30',
    'p0602' => 'P0602 / P1681',
    'bench_hang' => 'Bench hang',
    'provenance' => 'Provenance',
];

$folds = [
    'Slow' => [
        'slow_01',
        'slow_11',
        'keys_11',
        'engine_running_slow_01',
        'user_must_select_engine_stopped',
        'user_must_select_engine_running',
    ],
    'Fallback' => ['slow_fallback', 'fast_fallback'],
    'Kernel' => ['kernel_upload', 'kernel_c5', 'kernel_lists_86'],
    'Session' => ['session_35', 'session_c5', 'session_85_immo', 'session_86_immo'],
];
$brief = [
    'slow_01' => '0x01',
    'slow_11' => '0x11',
    'keys_11' => 'keys',
    'engine_running_slow_01' => 'running',
    'user_must_select_engine_stopped' => 'stopped',
    'user_must_select_engine_running' => 'select',
    'slow_fallback' => 'slow',
    'fast_fallback' => 'fast',
    'kernel_upload' => $svc['upload'],
    'kernel_c5' => $svc['checksum'],
    'kernel_lists_86' => $svc['development'],
    'session_35' => $svc['upload'],
    'session_c5' => $svc['checksum'],
    'session_85_immo' => $svc['programming'],
    'session_86_immo' => $svc['development'],
];
$foldOf = [];
foreach ($folds as $name => $cols) {
    foreach ($cols as $col) {
        $foldOf[$col] = $name;
    }
}

function h(string $value): string
{
    return htmlspecialchars($value, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

function ecu_link(string $pn, ?string $label = null): string
{
    return '<a href="?pn=' . rawurlencode($pn) . '"><code>' . h($label ?? $pn) . '</code></a>';
}

function ext_link(string $href, string $label): string
{
    return '<a href="' . h($href) . '">' . h($label) . '</a>';
}

function key_text(string $hex): string
{
    if (strlen($hex) === 4 && ctype_xdigit($hex)) {
        return strtoupper(substr($hex, 0, 2) . ' ' . substr($hex, 2, 2));
    }
    return $hex;
}

function catalog_bit(array $sig, string $col, string $name, bool $optional = false): string
{
    $value = $sig[$col] ?? '';
    if ($value === '' || $value === 'unknown') {
        return $optional ? '' : 'The catalog does not record ' . h($name) . '.';
    }
    if ($col === 'keys_11') {
        $value = key_text($value);
    }
    return ($optional ? ' ' : '') . h($name) . ' ' . h($value) . '.';
}

function shape_flow(array $sig, array $brief, array $labels): string
{
    $kwp = 'https://github.com/NefMoto/NefMotoOpenSource/blob/master/docs/KWP2000.md';
    $flashing = 'https://github.com/NefMoto/NefMotoOpenSource/blob/master/docs/user-guide/flashing.md';
    $logger = 'https://github.com/nyetlabs/me7-logger/blob/master/docs/kwp-connect.md';
    $lists = catalog_bit($sig, 'kernel_lists_86', $labels['kernel_lists_86'], true);
    if ($lists !== '') {
        $lists .= ' That is the programming kernel\'s compare, not the stock session arm me7-logger scans.';
    }
    $slow01 = $sig['slow_01'] ?? '';
    $keys11 = $sig['keys_11'] ?? '';
    $flasher = ($slow01 === '' || $slow01 === 'unknown')
        ? ' This table has no recorded slow 0x01 row. The flasher default is still slow 0x01 ('
            . ext_link($kwp, 'KWP2000 notes') . ').'
        : ' Both tools start here. The flasher defaults to slow 0x01, and uses 0x11 when that row is direct KWP ('
            . ext_link($kwp, 'KWP2000 notes') . ').';
    $loggerUse = $keys11 === 'df8f'
        ? ' me7-logger uses SLOW-0x11 ('
        : ' me7-logger prefers the address where KWP lives (';
    $steps = [
        catalog_bit($sig, 'connect', 'Connect') . ' '
            . catalog_bit($sig, 'slow_01', 'Slow 0x01') . ' '
            . catalog_bit($sig, 'slow_11', 'Slow 0x11')
            . catalog_bit($sig, 'keys_11', 'Slow 0x11 keys', true)
            . $flasher . $loggerUse
            . ext_link($logger, 'kwp-connect') . ').',
        catalog_bit($sig, 'session_86_immo', $brief['session_86_immo'])
            . ' me7-logger opens it for the RAM handler when its own scan finds the arm; otherwise it stays on stock 0x23 at 10400. The flasher opens it from the default session before a read\'s upload probe ('
            . ext_link($flashing, 'flashing') . ').',
        catalog_bit($sig, 'session_85_immo', $brief['session_85_immo'])
            . ' The flasher opens it from the default session before a write. A failed open erases nothing. me7-logger does not open it to log ('
            . ext_link($flashing, 'flashing') . ').',
        catalog_bit($sig, 'kernel_upload', $brief['kernel_upload'])
            . catalog_bit($sig, 'session_35', $labels['session_35'], true)
            . $lists
            . ' The flasher sends RequestUpload. A development-session probe of 0x11, 0x90, or 0x33 opens programming once. me7-logger does not send it ('
            . ext_link($kwp, 'KWP2000 notes') . ').',
        catalog_bit($sig, 'kernel_c5', $brief['kernel_c5'])
            . catalog_bit($sig, 'session_c5', $labels['session_c5'], true)
            . ' The flasher uses it for a diff read or diff write. A programming session with no upload still tries it. me7-logger does not send it ('
            . ext_link($flashing, 'flashing') . ').',
    ];
    return '<ol class="flow">' . implode('', array_map(fn($step) => '<li>' . $step . '</li>', $steps)) . '</ol>';
}

function load_tsv(string $path): array
{
    $lines = file($path, FILE_IGNORE_NEW_LINES);
    if ($lines === false || $lines === []) {
        return [];
    }
    $header = explode("\t", array_shift($lines));
    $rows = [];
    foreach ($lines as $line) {
        if ($line === '') {
            continue;
        }
        $cols = explode("\t", $line);
        if (count($cols) !== count($header)) {
            continue;
        }
        $row = array_combine($header, $cols);
        if (substr_count($row['image'], '-') !== 1) {
            continue;
        }
        $rows[] = $row;
    }
    return $rows;
}

function match_pn(string $image, string $pn): bool
{
    $image = strtoupper($image);
    if ($image === $pn || str_starts_with($image, $pn . '-')) {
        return true;
    }
    return pn_prefix(base_pn($image)) === $pn;
}

function base_pn(string $image): string
{
    $cut = strrpos($image, '-');
    return $cut === false ? $image : substr($image, 0, $cut);
}

function version_of(string $image): string
{
    $cut = strrpos($image, '-');
    return $cut === false ? '' : substr($image, $cut + 1);
}

function common_version(string $version): bool
{
    return (bool) preg_match('/^0\d{3}$/', $version);
}

function family_label(string $family): string
{
    if (preg_match('/^M(3\.8|5\.9)(\d)$/', $family, $match)) {
        return 'M' . $match[1] . '.' . $match[2] . ' (ident ' . $family . ')';
    }
    return $family;
}

function known_values(array $rows, string $col): array
{
    $out = [];
    foreach ($rows as $row) {
        $value = $row[$col] ?? '';
        if ($value === '' || $value === 'unknown') {
            continue;
        }
        $out[$value] = true;
    }
    $values = array_keys($out);
    sort($values);
    return $values;
}

function cpu_kind(string $cpu): string
{
    if (preg_match('/^(F27x|C167|87C196)(@[0-9]+MHz)?$/', $cpu, $match)) {
        return $match[1];
    }
    return '';
}

function cpu_values(array $rows): array
{
    $out = [];
    foreach ($rows as $row) {
        $cpu = $row['cpu'] ?? '';
        if (cpu_kind($cpu) !== '') {
            $out[$cpu] = true;
        }
    }
    $values = array_keys($out);
    sort($values);
    return $values;
}

function cpu_of(array $row): string
{
    $cpu = $row['cpu'] ?? '';
    if (cpu_kind($cpu) !== '') {
        return $cpu;
    }
    $family = $row['family'] ?? '';
    return $family !== '' ? $family : 'unknown';
}

function class_key(array $row): ?string
{
    if (($row['status'] ?? '') !== 'ok') {
        return null;
    }
    $cpu = cpu_of($row);
    if (cpu_kind($cpu) === '87C196') {
        $token = $row['ident'] ?? 'unknown';
        $size = $row['flash_size'] ?? 'unknown';
        if ($token === '' || $token === 'unknown' || $size === '' || $size === 'unknown') {
            return null;
        }
        return implode("\t", [$cpu, $size, $token]);
    }
    if ($cpu === 'unknown') {
        return null;
    }
    $parts = [$cpu];
    foreach (['flash_size', 'syscon', 'windows', 'idchip'] as $col) {
        $value = $row[$col] ?? 'unknown';
        if ($value === '' || $value === 'unknown') {
            return null;
        }
        $parts[] = $value;
    }
    return implode("\t", $parts);
}

function class_line(array $row): string
{
    $cpu = cpu_of($row);
    $head = $row['flash_size'] . ', ' . $cpu;
    if (cpu_kind($cpu) === '87C196') {
        return $head . ', ident ' . ($row['ident'] ?? '');
    }
    $select = ($row['cscfg'] ?? '') === 'early' ? 'early chip select' : 'latched chip select';
    $id = ($row['idchip'] ?? '') === 'yes' ? 'reads IDCHIP' : 'no IDCHIP read';
    return $head . ', SYSCON ' . $row['syscon'] . ', ' . $select . ', ' . $id;
}

function group_versions(array $images): array
{
    $groups = [];
    foreach ($images as $image) {
        $groups[base_pn($image)][] = version_of($image);
    }
    ksort($groups);
    return $groups;
}

function pn_prefix(string $base): string
{
    if (preg_match('/^([0-9A-Z]*\d)[A-Z]{1,3}$/', $base, $match)) {
        return $match[1];
    }
    return $base;
}

function vehicles_path(): string
{
    $env = getenv('ECU_VEHICLES');
    if (is_string($env) && $env !== '' && is_file($env)) {
        return $env;
    }
    return dirname(__DIR__) . '/vehicles.yaml';
}

function load_vehicles(string $path): array
{
    if ($path === '' || !is_file($path)) {
        return [];
    }
    $out = [];
    foreach (file($path, FILE_IGNORE_NEW_LINES) as $line) {
        if (!preg_match('/^([0-9A-Z][0-9A-Z.-]*):\s*\{(.*)\}\s*$/', $line, $match)) {
            continue;
        }
        $fields = ['engine' => '', 'code' => ''];
        if (preg_match_all('/([A-Za-z_]+):\s*(?:"([^"]*)"|([^,}]*))/', $match[2], $pairs, PREG_SET_ORDER)) {
            foreach ($pairs as $pair) {
                if ($pair[1] === 'engine' || $pair[1] === 'code') {
                    $fields[$pair[1]] = trim($pair[2] !== '' ? $pair[2] : $pair[3]);
                }
            }
        }
        $out[$match[1]] = $fields;
    }
    return $out;
}

function image_name(string $base, string $version): string
{
    return $version === '' ? $base : $base . '-' . $version;
}

function vehicle_fields(array $vehicles, string $image): array
{
    return $vehicles[$image] ?? ['engine' => '', 'code' => ''];
}

function vehicle_id(array $fields): string
{
    return $fields['engine'] . "\t" . $fields['code'];
}

function engine_label(array $fields): string
{
    return trim($fields['engine'] . ' ' . $fields['code']);
}

function engine_labels(array $images, array $vehicles): array
{
    $out = [];
    foreach ($images as $image) {
        $text = engine_label(vehicle_fields($vehicles, $image));
        if ($text !== '') {
            $out[$text] = true;
        }
    }
    $values = array_keys($out);
    sort($values);
    return $values;
}

function engine_note(string $text): string
{
    if ($text === '') {
        return '';
    }
    return ' <span class="engine">' . h($text) . '</span>';
}

function marked(string $html, bool $on): string
{
    return $on ? '<strong>' . $html . '</strong>' : $html;
}

function index_list(array $images, array $query, array $known = [], array $vehicles = []): string
{
    $parts = [];
    foreach (group_versions($images) as $base => $versions) {
        $hit = false;
        $labels = [];
        $odd = false;
        $versionLinks = [];
        foreach ($versions as $version) {
            $image = image_name($base, $version);
            $queryHit = isset($query[$image]);
            $hit = $hit || $queryHit;
            $text = isset($vehicles[$image]) ? engine_label($vehicles[$image]) : '';
            if ($text !== '') {
                $labels[$text] = true;
            }
            $odd = $odd || !common_version($version);
            $versionLinks[] = marked(ecu_link($image, $version), $queryHit) . engine_note($text);
        }
        $index = substr($base, strlen(pn_prefix($base)));
        $link = marked(ecu_link($base, $index === '' ? $base : $index), $hit);
        $split = isset($known[$base]) && count($known[$base]) > count($versions);
        if ($split || count($labels) > 1 || $odd) {
            $parts[] = $link . ' ' . implode(', ', $versionLinks);
            continue;
        }
        $parts[] = $link . engine_note(array_key_first($labels) ?? '');
    }
    return implode('; ', $parts);
}

$missing = array_filter(
    ['kwp-shape-catalog.tsv' => $kwpPath, 'flash-shape-catalog.tsv' => $flashPath],
    fn($path) => !is_file($path)
);
$pn = strtoupper(trim((string) ($_GET['pn'] ?? '8D0907551M')));
$pn = preg_replace('/\.BIN$/', '', $pn) ?? $pn;
$pn = preg_replace('/\s+/', '', $pn) ?? $pn;
$bad = $pn !== '' && !preg_match('/^[A-Z0-9-]+$/', $pn);

$kwpHits = [];
$flashHits = [];
$shapes = [];
$kwpVersions = [];
$flashVersions = [];
$vehicles = [];
$imageClass = [];
$tableRows = [];
$byPrefix = [];
$hitClass = [];
$columnOrder = [];
$queryPrefixes = [];
$tablePrefixes = [];
if ($missing === [] && $pn !== '' && !$bad) {
    $kwp = load_tsv($kwpPath);
    $flash = load_tsv($flashPath);
    $vehicles = load_vehicles(vehicles_path());
    foreach ($kwp as $row) {
        $kwpVersions[base_pn($row['image'])][] = version_of($row['image']);
        if (match_pn($row['image'], $pn)) {
            $kwpHits[] = $row;
        }
    }
    $byClass = [];
    foreach ($flash as $row) {
        $image = $row['image'];
        $base = base_pn($image);
        $flashVersions[$base][] = version_of($image);
        $key = class_key($row);
        $imageClass[$image] = $key;
        $byPrefix[pn_prefix($base)][] = $row;
        if ($key !== null) {
            $byClass[$key][] = $image;
        }
        if (!match_pn($image, $pn)) {
            continue;
        }
        $flashHits[$image] = $row;
        $queryPrefixes[pn_prefix($base)] = true;
        if ($key !== null) {
            $hitClass[$key] = $row;
        }
    }
    foreach ($flashVersions as $base => $versions) {
        $known = [];
        $common = [];
        foreach ($versions as $version) {
            if (!common_version($version)) {
                continue;
            }
            $common[] = $version;
            $fields = $vehicles[image_name($base, $version)] ?? null;
            if ($fields === null || vehicle_id($fields) === "\t") {
                continue;
            }
            $known[vehicle_id($fields)] = $fields;
        }
        if (count($known) !== 1) {
            continue;
        }
        $fields = array_values($known)[0];
        foreach ($common as $version) {
            $image = image_name($base, $version);
            if (!isset($vehicles[$image])) {
                $vehicles[$image] = $fields;
            }
        }
    }
    usort($kwpHits, fn($a, $b) => $a['image'] <=> $b['image']);
    foreach ($kwpHits as $row) {
        $sig = $row;
        unset($sig['image']);
        $id = json_encode($sig);
        $shapes[$id]['rows'][] = $row;
        $shapes[$id]['sig'] = $sig;
    }
    $columnOrder = array_keys($hitClass);
    usort($columnOrder, function (string $a, string $b) use ($hitClass): int {
        $left = $hitClass[$a];
        $right = $hitClass[$b];
        return [$left['flash_size'], $left['syscon'], $left['idchip']]
            <=> [$right['flash_size'], $right['syscon'], $right['idchip']];
    });
    $rowPrefixes = [];
    foreach ($columnOrder as $key) {
        foreach ($byClass[$key] as $image) {
            $rowPrefixes[pn_prefix(base_pn($image))] = true;
        }
    }
    $tablePrefixes = array_keys($rowPrefixes);
    usort($tablePrefixes, function (string $a, string $b) use ($queryPrefixes): int {
        return [isset($queryPrefixes[$a]) ? 0 : 1, $a] <=> [isset($queryPrefixes[$b]) ? 0 : 1, $b];
    });
    $queryCode = [];
    foreach (array_keys($flashHits) as $image) {
        $queryCode[pn_prefix(base_pn($image))][vehicle_id(vehicle_fields($vehicles, $image))] = true;
    }
    foreach ($tablePrefixes as $prefix) {
        $groups = [];
        foreach ($byPrefix[$prefix] as $row) {
            $class = $imageClass[$row['image']];
            if ($class === null || !isset($hitClass[$class])) {
                continue;
            }
            $fields = vehicle_fields($vehicles, $row['image']);
            $id = vehicle_id($fields);
            $groups[$id]['fields'] = $fields;
            $groups[$id]['images'][] = $row['image'];
        }
        $ids = array_keys($groups);
        usort($ids, function (string $a, string $b) use ($queryCode, $prefix): int {
            return [isset($queryCode[$prefix][$a]) ? 0 : 1, $a === "\t" ? 1 : 0, $a]
                <=> [isset($queryCode[$prefix][$b]) ? 0 : 1, $b === "\t" ? 1 : 0, $b];
        });
        foreach ($ids as $id) {
            $tableRows[] = [
                'prefix' => $prefix,
                'label' => engine_label($groups[$id]['fields']),
                'query' => isset($queryCode[$prefix][$id]),
                'images' => $groups[$id]['images'],
            ];
        }
    }
}
$found = $kwpHits !== [] || $flashHits !== [];
?>
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title><?= $pn !== '' ? h($pn) . ' — ' : '' ?>ECU shape</title>
<style>
html { color-scheme: dark; }
body { font: 16px/1.45 system-ui, sans-serif; margin: 2rem auto; max-width: 72rem; padding: 0 1rem; background: #1c1c1e; color: #f2f2f7; }
h1 { font-size: 1.4rem; margin: 0 0 1rem; }
.board { font-size: 1.35rem; font-weight: 650; margin: 0 0 1.2rem; }
.engines { font-size: 1.15rem; margin: 0 0 1.2rem; }
.board + .engines { margin-top: -1rem; }
h2 { font-size: 1.05rem; margin: 1.6rem 0 0.4rem; }
table { border-collapse: collapse; width: 100%; margin: 0.4rem 0 1rem; }
th, td { text-align: left; vertical-align: top; padding: 0.4rem 0.55rem; border-top: 1px solid #3a3a3c; }
th { font-weight: 600; }
.part { white-space: nowrap; }
tr.query td, tr.query th { background: #2a3340; }
.colhead .windows { display: block; font-weight: 400; color: #aeaeb2; font-size: 0.82rem; }
form { display: flex; gap: 0.5rem; margin-bottom: 1.4rem; }
input { font: inherit; padding: 0.35rem 0.5rem; flex: 1; }
button { font: inherit; padding: 0.35rem 0.7rem; }
.facts { --label: 12rem; --gap: 1.25rem; display: grid; grid-template-columns: var(--label) minmax(0, 1fr); column-gap: var(--gap); row-gap: 0.7rem; align-items: baseline; margin: 0.6rem 0 1.2rem; }
.facts > dt, .facts > .name { color: #8e8e93; }
.facts > dd { margin: 0; }
.pairs { display: flex; flex-wrap: wrap; gap: 0.2rem 1.15rem; }
.pair { white-space: nowrap; }
.pair .k { color: #8e8e93; margin-right: 0.35rem; }
a { color: #6cb4ff; }
code { font-size: 0.92em; }
.note, .miss, .engine { color: #aeaeb2; }
.caution { margin: 0 0 1.2rem; }
.flow { margin: 0.2rem 0 1.4rem; padding-left: 1.2rem; }
.flow li { margin: 0.35rem 0; }
.windows { overflow-wrap: anywhere; }
</style>
</head>
<body>
<h1>ECU shape</h1>
<p class="note"><?= ext_link('https://github.com/nyetlabs/ecu-shape/', 'ecu-shape') ?> · <?= ext_link('https://github.com/NefMoto/NefMotoOpenSource', 'NefMoto ECU Flasher') ?> · <?= ext_link('https://github.com/nyetlabs/me7-logger', 'me7-logger') ?></p>
<form method="get">
<label>Part number <input name="pn" value="<?= h($pn) ?>" placeholder="8D0907551M" autofocus></label>
<button type="submit">Look up</button>
</form>
<?php if ($missing !== []): ?>
<p class="miss">Missing <?= h(implode(', ', array_keys($missing))) ?>. From the checkout, run <code>make catalog</code>.</p>
<?php elseif ($bad): ?>
<p class="miss">Use letters, digits, and hyphens.</p>
<?php elseif ($pn === ''): ?>
<p class="note">Part number, or the part prefix. <?= ecu_link('4B0906018') ?> is every index of that part. <?= ecu_link('4B0906018DH') ?> is that software only.</p>
<?php elseif (!$found): ?>
<p class="miss">No catalog row for <?= h($pn) ?>.</p>
<?php else: ?>
<?php
$board = array_filter([
    implode(', ', array_map(family_label(...), known_values(array_merge($flashHits, $kwpHits), 'family'))),
    implode(', ', cpu_values($flashHits)),
    implode(', ', known_values($flashHits, 'flash_size')),
]);
$hitImages = array_keys($flashHits);
foreach ($kwpHits as $row) {
    $hitImages[] = $row['image'];
}
$engines = engine_labels($hitImages, $vehicles);
?>
<?php if ($board !== []): ?>
<p class="board"><?= h(implode(' · ', $board)) ?></p>
<?php endif; ?>
<?php if ($engines !== []): ?>
<p class="engines"><?= h(implode(', ', $engines)) ?></p>
<?php endif; ?>
<?php
$p0602Images = [];
foreach ($kwpHits as $row) {
    if (($row['p0602'] ?? '') === 'yes') {
        $p0602Images[] = $row['image'];
    }
}
$p0602Note = 'https://github.com/NefMoto/NefMotoOpenSource/blob/master/docs/P1681-P0602.md';
?>
<?php if ($p0602Images !== []): ?>
<p class="caution"><strong>This software stores P0602 / P1681 after an unfinished flash read or write. Be careful reading or writing <?= h(implode(', ', $p0602Images)) ?>.</strong> <?= ext_link($p0602Note, 'P1681 and P0602') ?></p>
<?php endif; ?>
<h2>Shape</h2>
<?php if ($shapes === []): ?>
<p class="miss">No KWP shape row for <?= h($pn) ?>.</p>
<?php endif; ?>
<?php foreach ($shapes as $shape): ?>
<?php
$sig = $shape['sig'];
$shown = [];
foreach (array_keys($labels) as $col) {
    if (!isset($sig[$col])) {
        continue;
    }
    if (in_array($col, ['connect', 'provenance', 'p0602'], true) || ($sig[$col] !== '' && $sig[$col] !== 'unknown')) {
        $shown[] = $col;
    }
}
$versions = array_map(fn($row) => $row['image'], $shape['rows']);
$shapePrefixes = [];
foreach ($versions as $image) {
    $shapePrefixes[pn_prefix(base_pn($image))][] = $image;
}
ksort($shapePrefixes);
?>
<?php if (count($shapePrefixes) > 1 || count(group_versions($versions)) > 1): ?>
<table>
<thead><tr><th>Part</th><th>Software</th></tr></thead>
<tbody>
<?php foreach ($shapePrefixes as $prefix => $images): ?>
<tr><th class="part" scope="row"><?= ecu_link($prefix) ?></th><td><?= index_list($images, [], $kwpVersions, $vehicles) ?></td></tr>
<?php endforeach; ?>
</tbody>
</table>
<?php else: ?>
<?php
$only = base_pn($versions[0]);
$split = isset($kwpVersions[$only]) && count($kwpVersions[$only]) > count(group_versions($versions)[$only]);
?>
<p><?= $split ? index_list($versions, [], $kwpVersions, $vehicles) : ecu_link($only) ?></p>
<?php endif; ?>
<div class="facts">
<?php
$opened = [];
foreach ($shown as $col):
    $name = $foldOf[$col] ?? '';
    if ($name !== '') {
        if (isset($opened[$name])) {
            continue;
        }
        $opened[$name] = true;
        $rows = array_values(array_filter($folds[$name], fn($item) => in_array($item, $shown, true)));
        ?>
<span class="name"><?= h($name) ?></span><span class="pairs"><?php foreach ($rows as $item): ?><span class="pair" title="<?= h($labels[$item]) ?>"><span class="k"><?= h($brief[$item]) ?></span><?= h($item === 'keys_11' ? key_text($sig[$item]) : $sig[$item]) ?></span><?php endforeach; ?></span>
        <?php
        continue;
    }
    ?>
<dt><?= h($labels[$col]) ?></dt><dd><?= $col === 'p0602' && $sig[$col] === 'yes' ? '<strong>' . h($sig[$col]) . '</strong>' : h($sig[$col]) ?></dd>
<?php endforeach; ?>
</div>
<?= shape_flow($sig, $brief, $labels) ?>
<?php endforeach; ?>

<h2>Cross-flash</h2>
<?php if ($flashHits === []): ?>
<p class="miss">No hardware row for <?= h($pn) ?>.</p>
<?php elseif ($columnOrder === []): ?>
<p><?= index_list(array_keys($flashHits), [], $flashVersions, $vehicles) ?> is not in a cross-flash group. It matches nothing.</p>
<?php else: ?>
<p class="note">Each known engine code has its own row. Software with no engine code shares one row for that part number. A -0xxx version stands for that part. Any other software suffix is shown on its own. A different board for this part is listed under the table and is not a cross-flash.<?php
$kxColumn = false;
foreach ($columnOrder as $key) {
    if (cpu_kind(cpu_of($hitClass[$key])) === '87C196') {
        $kxColumn = true;
    }
}
?><?= $kxColumn ? ' An 87C196 column is the ident token. That grouping is a conjecture.' : '' ?></p>
<table>
<thead>
<tr>
<th class="part">Part</th>
<th>Engine code</th>
<?php foreach ($columnOrder as $key): ?>
<th class="colhead"><?= h(class_line($hitClass[$key])) ?><?php if (($hitClass[$key]['windows'] ?? 'unknown') !== 'unknown'): ?><code class="windows"><?= h($hitClass[$key]['windows']) ?></code><?php endif; ?></th>
<?php endforeach; ?>
</tr>
</thead>
<tbody>
<?php foreach ($tableRows as $entry): ?>
<tr class="<?= $entry['query'] ? 'query' : '' ?>">
<th class="part" scope="row"><?= $entry['prefix'] !== '' ? ecu_link($entry['prefix']) : '' ?></th>
<td class="part"><?= h($entry['label']) ?></td>
<?php foreach ($columnOrder as $key): ?>
<?php
$images = [];
foreach ($entry['images'] as $image) {
    if ($imageClass[$image] === $key) {
        $images[] = $image;
    }
}
?>
<td><?= index_list($images, $flashHits, $flashVersions) ?></td>
<?php endforeach; ?>
</tr>
<?php endforeach; ?>
</tbody>
</table>
<?php
$otherBoards = [];
foreach (array_keys($queryPrefixes) as $prefix) {
    foreach ($byPrefix[$prefix] as $row) {
        $key = $imageClass[$row['image']];
        if ($key !== null && isset($hitClass[$key])) {
            continue;
        }
        $label = $key === null ? 'not classified' : class_line($row);
        $otherBoards[$prefix][$label][] = $row['image'];
    }
}
?>
<?php if ($otherBoards !== []): ?>
<p class="note">Other software of this part uses a different board.</p>
<?php foreach ($otherBoards as $prefix => $groups): ?>
<?php ksort($groups); ?>
<p><?= ecu_link($prefix) ?><?php foreach ($groups as $label => $images): ?><?php
$byCode = [];
foreach ($images as $image) {
    $byCode[engine_label(vehicle_fields($vehicles, $image))][] = $image;
}
ksort($byCode);
?><br><?= h($label) ?>: <?php
$bits = [];
foreach ($byCode as $code => $coded) {
    $list = index_list($coded, $flashHits, $flashVersions);
    $bits[] = $code === '' ? $list : h($code) . ' ' . $list;
}
echo implode('; ', $bits);
?><?php endforeach; ?></p>
<?php endforeach; ?>
<?php endif; ?>
<?php endif; ?>
<?php endif; ?>
</body>
</html>
