<?php

// How long data is kept, in days. The privacy page shows these values.
return [
    'raw_webhook_days' => (int) env('RETENTION_RAW_WEBHOOK_DAYS', 90),
    'voice_days' => (int) env('RETENTION_VOICE_DAYS', 30),
    'upload_days' => 7,
];
