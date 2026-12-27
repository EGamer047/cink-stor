# Signed webhook and Amazon SNS

Configure these integrations in Settings → Notifications. Save the integration
before sending a test. Credentials are encrypted with the existing credential
key and are omitted from settings responses. Leaving a saved secret blank
preserves its previous value.

## Signed webhook

Enter a public HTTPS endpoint on port 443 and a signing secret of at least
16 characters. Credentials, query strings and fragments are not accepted in
the endpoint URL. DNS must resolve exclusively to public addresses. Delivery
pins the resolved address while verifying the TLS hostname and does not follow
redirects.

The request body is UTF-8 JSON containing `source` and `message`. The
`X-Cink-Signature` header has the form `t=<unix-seconds>,v1=<hex>`.
Compute HMAC-SHA256 over the timestamp, a period, and the exact raw request
body using the shared secret. Compare signatures in constant time and reject
timestamps outside an appropriate replay window. Receivers should return a
2xx status after accepting the message.

## Amazon SNS

Enter a topic ARN, AWS access key ID and secret access key. Static credentials
are supported. Grant the identity only `sns:Publish` on the intended topic.
The region is derived from the ARN. Standard and FIFO topics are supported.
Test sends publish a real message to the configured topic and can notify its
subscribers. AWS credentials are signed using the AWS SDK's SigV4 implementation.

AWS reference: https://docs.aws.amazon.com/sns/latest/api/API_Publish.html
