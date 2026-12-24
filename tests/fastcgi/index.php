<?php
declare(strict_types=1);

session_start();

header('Content-Type: application/json; charset=UTF-8');
header('X-FastCGI-Test: ok');

$scheme = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') ? 'https' : 'http';
$rawBody = file_get_contents('php://input');

$payload = [
    'php_version' => PHP_VERSION,
    'sapi' => PHP_SAPI,
    'method' => $_SERVER['REQUEST_METHOD'] ?? null,
    'uri' => $_SERVER['REQUEST_URI'] ?? null,
    'query' => $_SERVER['QUERY_STRING'] ?? null,
    'script_filename' => $_SERVER['SCRIPT_FILENAME'] ?? null,
    'protocol' => $_SERVER['SERVER_PROTOCOL'] ?? null,
    'scheme' => $_SERVER['REQUEST_SCHEME'] ?? $scheme,
    'secure' => ($scheme === 'https'),
    'remote_addr' => $_SERVER['REMOTE_ADDR'] ?? null,
    'remote_port' => isset($_SERVER['REMOTE_PORT']) ? (int) $_SERVER['REMOTE_PORT'] : null,
    'server_name' => $_SERVER['SERVER_NAME'] ?? null,
    'server_port' => isset($_SERVER['SERVER_PORT']) ? (int) $_SERVER['SERVER_PORT'] : null,
    'session_id' => session_id(),
    'x_forwarded_for' => $_SERVER['HTTP_X_FORWARDED_FOR'] ?? null,
    'x_forwarded_proto' => $_SERVER['HTTP_X_FORWARDED_PROTO'] ?? null,
    'body' => ($rawBody !== false && $rawBody !== '') ? $rawBody : null,
];

echo json_encode($payload, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES) . "\n";
