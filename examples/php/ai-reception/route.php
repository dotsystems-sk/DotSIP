<?php
// route.php: DotSIP asks this endpoint what to do with each call.
// Every incoming call is answered and handed to one agent, with the right "right-1".

// Who answers. This one line is the whole choice of the voice:
//   'agent-desk'    OpenAI
//   'agent-eleven'  ElevenLabs
//   'agent-gemini'  Google Gemini
//   'agent-grok'    xAI Grok
const AGENT = 'agent-desk';

header('Content-Type: application/json');

$ask = json_decode(file_get_contents('php://input'), true) ?: [];

// The call is over. DotSIP only reports it; the answer is discarded.
if (($ask['event'] ?? '') === 'ended') {
    echo json_encode(['format_version' => 1, 'action' => 'reject']);
    exit;
}

// A new call: answer it and hand it to the agent.
echo json_encode([
    'format_version' => 2,
    'commands' => [
        ['do' => 'answer'],
        ['do' => 'agent', 'agent' => AGENT, 'rights' => 'right-1'],
    ],
]);
