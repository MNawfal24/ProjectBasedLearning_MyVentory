<?php

namespace App\Services;

use Google\Auth\Credentials\ServiceAccountCredentials;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Log;
use RuntimeException;
use Throwable;

class FcmMessageSender
{
    private const SCOPE = 'https://www.googleapis.com/auth/firebase.messaging';

    /**
     * Send a Firebase notification. Delivery failures are logged and do not
     * roll back the stock movement that triggered the notification.
     *
     * @param  array<string, string>  $data
     */
    public function send(string $deviceToken, string $title, string $body, array $data = []): bool
    {
        $projectId = config('services.firebase.project_id');
        $credentialsPath = config('services.firebase.credentials');

        if (! $projectId || ! $credentialsPath || ! is_file($credentialsPath)) {
            Log::warning('FCM is not configured; stock push notification was not sent.');

            return false;
        }

        try {
            $credentials = json_decode(
                file_get_contents($credentialsPath),
                true,
                512,
                JSON_THROW_ON_ERROR,
            );
            $accessToken = Cache::remember('firebase.messaging.access_token', now()->addMinutes(50), function () use ($credentials) {
                $auth = new ServiceAccountCredentials(self::SCOPE, $credentials);
                $token = $auth->fetchAuthToken()['access_token'] ?? null;

                if (! is_string($token) || $token === '') {
                    throw new RuntimeException('Google OAuth did not return an access token.');
                }

                return $token;
            });

            Http::timeout(10)
                ->withToken($accessToken)
                ->post("https://fcm.googleapis.com/v1/projects/{$projectId}/messages:send", [
                    'message' => [
                        'token' => $deviceToken,
                        'notification' => [
                            'title' => $title,
                            'body' => $body,
                        ],
                        'data' => $data,
                        'android' => [
                            'notification' => [
                                'channel_id' => 'stock_alerts',
                            ],
                        ],
                    ],
                ])
                ->throw();

            return true;
        } catch (Throwable $exception) {
            Log::error('FCM stock notification delivery failed.', [
                'exception' => $exception::class,
            ]);

            return false;
        }
    }
}
