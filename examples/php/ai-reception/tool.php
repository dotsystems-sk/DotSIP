<?php
// tool.php: DotSIP POSTs here each time the agent uses a tool.
// "tool" says which tool, "arguments" holds what the model filled in.
// Hanging up needs nothing here: DotSIP confirms end_call itself.

header('Content-Type: application/json');

$call = json_decode(file_get_contents('php://input'), true) ?: [];
$tool = (string)($call['tool'] ?? '');
$args = is_array($call['arguments'] ?? null) ? $call['arguments'] : [];

if ($tool === 'check_opening_hours') {
    // In a real system these come from your database.
    $hours = [
        'monday' => '8:00 to 16:00', 'tuesday' => '8:00 to 16:00', 'wednesday' => '8:00 to 18:00',
        'thursday' => '8:00 to 16:00', 'friday' => '8:00 to 14:00',
        'saturday' => 'closed', 'sunday' => 'closed',
    ];
    $day = strtolower(trim((string)($args['day'] ?? '')));

    // Never trust the arguments: the model filled them from what a stranger said.
    if (!isset($hours[$day])) {
        echo json_encode([
            'ok' => false,
            'message' => 'I can tell you the opening hours for any day of the week, Monday to Sunday. Which day do you mean?',
        ]);
        exit;
    }

    $open = $hours[$day];
    echo json_encode([
        'ok' => true,
        'result' => ['day' => $day, 'hours' => $open],
        'message' => $open === 'closed' ? "On $day we are closed." : "On $day we are open from $open.",
    ]);
    exit;
}

// A tool this endpoint does not know.
echo json_encode(['ok' => false, 'error' => 'unknown tool']);
