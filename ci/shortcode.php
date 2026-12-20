<?php
// Run with wp eval-file against the installed package.

function expect_value($label, $expected, $actual) {
    if ($expected !== $actual) {
        WP_CLI::error("$label: expected " . var_export($expected, true) . ', got ' . var_export($actual, true));
    }
}

function next_map($html) {
    if (!$html->next_tag(array('tag_name' => 'DIV', 'class_name' => 'openfreemap'))) {
        WP_CLI::error('Expected a rendered map container.');
    }
    return $html->get_attribute('id');
}

function check_map($label, $shortcode, $expected) {
    $html = new WP_HTML_Tag_Processor(do_shortcode($shortcode));
    next_map($html);
    foreach ($expected as $attribute => $value) {
        $actual = $html->get_attribute($attribute);
        if ($attribute === 'data-style' && is_string($actual)) {
            $actual = wp_parse_url($actual, PHP_URL_PATH);
        }
        expect_value("$label / $attribute", $value, $actual);
    }
}

$styles = '/wp-content/plugins/wp-openfreemap/vendor/openfreemap/styles/';
$defaults = array(
    'data-lat' => '47.1092664',
    'data-lon' => '12.3453356',
    'data-zoom' => '16.5',
    'data-color' => '#ff0000',
    'style' => 'width: 100%; height: 450px;',
    'data-popup' => '',
    'data-style' => $styles . 'bright',
);

check_map('defaults', '[openfreemap]', $defaults);
check_map(
    'custom',
    '[openfreemap lat="-42.5" lon="172.25" zoom="8" color="#33aa55" height="50vh" popup_text="<strong>Kia ora</strong>" style="dark"]',
    array(
        'data-lat' => '-42.5',
        'data-lon' => '172.25',
        'data-zoom' => '8',
        'data-color' => '#33aa55',
        'style' => 'width: 100%; height: 50vh;',
        'data-popup' => '<strong>Kia ora</strong>',
        'data-style' => $styles . 'dark',
    )
);
check_map(
    'invalid attributes',
    '[openfreemap lat="north" lon="east" zoom="near" color="blue" height="large" style="unknown"]',
    $defaults
);
check_map(
    'out of bounds',
    '[openfreemap lat="100" lon="-200" zoom="30"]',
    array_replace($defaults, array('data-lat' => '90', 'data-lon' => '-180', 'data-zoom' => '22'))
);

$html = new WP_HTML_Tag_Processor(do_shortcode('[openfreemap] [openfreemap]'));
$first = next_map($html);
$second = next_map($html);
if (!is_string($first) || !is_string($second) || $first === '' || $second === '' || $first === $second) {
    WP_CLI::error('Expected two map containers with distinct, nonempty IDs.');
}

WP_CLI::success('Shortcode defaults, custom attributes, invalid input, and distinct map IDs.');
