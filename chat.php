<?php
header("Content-Type: application/json; charset=utf-8");

// Get user message from POST JSON
$input = json_decode(file_get_contents("php://input"), true);
$message = isset($input["message"]) ? $input["message"] : "";

// Path to Python executable and script
$python = "C:\\Users\\Dell\\AppData\\Local\\Programs\\Python\\Python313\\python.exe";
$script = "C:\\xampp\\htdocs\\erpchatbot\\app.py";

// Build command with argument if message exists
$cmd = "\"$python\" \"$script\"";
if (!empty($message)) {
    $cmd .= " " . escapeshellarg($message);
}

// Execute Python script
exec($cmd, $output, $return_var);

// Process Python output
if ($return_var === 0 && !empty($output)) {
    // Join multiple lines in case Python prints JSON in multiple lines
    $json_output = implode("", $output);

    // Validate JSON
    $decoded = json_decode($json_output, true);
    if ($decoded === null) {
        // Invalid JSON returned
        echo json_encode([
            "error" => "Python returned invalid JSON",
            "raw_output" => $json_output
        ]);
    } else {
        // Valid JSON returned
        echo json_encode($decoded);
    }
} else {
    // Python failed
    echo json_encode([
        "error" => "⚠️ Python execution failed",
        "cmd" => $cmd,
        "output" => $output,
        "return_var" => $return_var
    ]);
}
?>
