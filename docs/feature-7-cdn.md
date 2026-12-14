
# Feature 7: Faster and Safer Website Delivery

## 1. Introduction

Feature 7 improves how the Distributed Waste Management System (DWMS) website delivers its files to users.

When someone visits a website, their browser downloads files such as HTML pages, images, fonts, JavaScript and CSS. Downloading the same files repeatedly can waste time and internet data.

This feature introduces **caching rules**, **CDN-ready configuration** and **browser security headers** to make website delivery more efficient and secure.

The implementation focuses on configuring these protections and testing the configuration. It does not claim that a production CDN has already been deployed.

## 2. The Problem This Feature Solves

Without suitable caching rules, a browser may repeatedly download files that have not changed.

This can cause:

- Slower website loading.
- Unnecessary use of internet data.
- Extra requests to the website server.
- A risk that users may continue using outdated website files if caching is configured incorrectly.

Websites also need security instructions that help browsers handle content safely.

Feature 7 addresses these problems by defining how different website files should be cached and by adding security-related HTTP headers.

## 3. Objectives of the Implementation

The implementation has the following objectives:

1. Create one central configuration describing the caching rules.
2. Allow versioned website assets to be cached for a longer period.
3. Make HTML pages and service worker files revalidate so browsers can check for updates.
4. Prevent specified API responses from being stored in public caches.
5. Define suitable caching rules for icons, fonts, translations and the website manifest.
6. Provide configuration files for different hosting environments, including Nginx and Cloudflare Pages/Netlify-style headers.
7. Create automated offline tests to check the configuration and cache policy.

## 4. Understanding the Main Concepts

### 4.1 What is caching?

Caching means temporarily keeping a copy of a file so that it can be reused instead of downloading it again every time.

For example, if a user visits a website and downloads its logo, the browser may keep a copy. When the user visits again, the browser can reuse that copy according to the caching rules.

### 4.2 What is a CDN?

A Content Delivery Network (CDN) is a network of servers that helps deliver website content to users.

A CDN can keep copies of website files in different locations. This can reduce the distance that content needs to travel and improve delivery speed.

This project provides CDN-ready configuration. It does not claim that the configuration has been deployed to a live CDN.

### 4.3 What are HTTP security headers?

HTTP security headers are instructions sent by a website server to a browser.

They help the browser decide how to handle website content and certain browser features.

For example, a header can help prevent a browser from interpreting a file as a different file type.

## 5. How the Implementation Works

The implementation uses a central cache policy and supporting configuration files.

The following diagram shows the intended configuration flow:

```mermaid
flowchart TD
    A[Website files and responses] --> B[Central cache policy]
    B --> C[Hosting configuration]
    C --> D[Browser receives HTTP headers]
    D --> E[Browser follows caching rules]
    E --> F[More efficient content delivery]
    C --> G[Automated configuration tests]
    G --> H[Check expected rules]
```

### Explanation of the flow

1. The website has different types of files and responses.
2. The central cache policy defines how each type should be handled.
3. Hosting configuration files apply the intended rules in supported hosting environments.
4. Browsers receive the relevant HTTP headers.
5. Browsers follow the caching instructions.
6. Automated tests check whether the expected configuration is present.

## 6. Caching Rules Implemented

Different website resources need different caching periods. For example, an image with a versioned filename can be cached for longer, while the main HTML page should be checked for updates.

The implementation defines the following rules:

| Website resource | Cache-Control rule | Purpose |
|---|---|---|
| `/v1/api/*` | `private, no-store` | Prevents the specified API responses from being stored in public caches. |
| `/` and `/index.html` | `public, max-age=0, must-revalidate` | Requires the browser to revalidate the main page before reusing it. |
| `/sw.js` and `/service-worker.js` | `public, max-age=0, must-revalidate` | Helps ensure service worker updates are checked. |
| `/manifest.webmanifest` | `public, max-age=3600` | Allows the website manifest to be cached for one hour. |
| `/assets/*` | `public, max-age=31536000, immutable` | Allows versioned assets to be cached for one year. |
| `/icons/*` and `/fonts/*` | `public, max-age=2592000` | Allows icons and fonts to be cached for 30 days. |
| `/locales/*` | `public, max-age=3600` | Allows translation files to be cached for one hour. |

### Why are the rules different?

- **Main HTML page:** It may change when the website is updated, so the browser should revalidate it.
- **Versioned assets:** These files can use content-hashed filenames, allowing the browser to cache them for longer.
- **Service workers:** They control parts of the website experience, so checking for updates is important.
- **Specified API responses:** These are marked private and not stored so that public caches do not retain them.
- **Icons, fonts and translations:** They can be reused, but their caching periods are shorter than those of versioned assets.

These rules apply to the paths listed above. They do not create new API endpoints or change the business logic of the DWMS application.

## 7. Security Improvements

The implementation defines the following HTTP security headers:

| Header | Configuration | Purpose |
|---|---|---|
| `X-Content-Type-Options` | `nosniff` | Prevents browsers from guessing a different content type. |
| `X-Frame-Options` | `DENY` | Prevents the website from being displayed inside a frame. |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | Limits the referrer information shared with other websites. |
| `Permissions-Policy` | `geolocation=(self), camera=(self), microphone=()` | Restricts browser access to selected features. |

These headers provide additional browser-side protections. They do not replace authentication, authorization or application-level security.

## 8. Configuration Files

The implementation is organised into separate files so that each part has a clear responsibility.

| File | Responsibility |
|---|---|
| `infrastructure/cdn/cache-policy.json` | Contains the central caching rules for website resources. |
| `infrastructure/cdn/_headers` | Defines HTTP headers in a format used by Cloudflare Pages and Netlify-style hosting. |
| `infrastructure/cdn/nginx.conf` | Provides Nginx configuration for a self-hosted or local web server. |
| `infrastructure/cdn/security-headers.conf` | Defines the security-related HTTP headers. |
| `tests/integration/cdn/test_cache_headers.py` | Contains automated offline tests for the cache configuration. |
| `mkdocs.yml` | Configures the project documentation site. |
| `docs/requirements.txt` | Lists the Python packages required to build the documentation. |
| `.readthedocs.yaml` | Defines the Read the Docs build configuration. |

### Why are there multiple configuration files?

Different hosting platforms use different configuration formats.

Keeping the rules in separate files makes the implementation easier to understand and maintain. It also allows the project to provide configuration for more than one hosting environment.

The Nginx configuration references a security-header snippet at `/etc/nginx/snippets/security-headers.conf`. A deployment must ensure that this snippet is available at the referenced location.

## 9. Practical Examples

### Example 1: A user opens the website

A user visits the DWMS website.

The browser requests the main HTML page. The caching rule tells the browser to revalidate the page before using a stored copy.

This helps the user receive the latest page when updates are available.

### Example 2: A user downloads a website image

The browser requests an image stored under `/assets/`.

The image can be cached for one year because versioned asset filenames are intended to change when the file content changes.

This reduces the need to download the same version repeatedly.

### Example 3: A user requests an API resource

A request matches the configured `/v1/api/*` path.

The response receives the `private, no-store` caching rule so that it is not retained by public caches.

## 10. Testing the Implementation

An automated test file is included:

`tests/integration/cdn/test_cache_headers.py`

The test suite contains 14 offline tests.

These tests check the configuration and expected caching and security-header rules.

To run the tests from the project root, use:

```bash
pytest -q tests/integration/cdn/test_cache_headers.py
```

### What do the tests demonstrate?

They provide evidence that the expected rules are present in the project configuration.

They do not, by themselves, prove that a live hosting provider or production browser is returning the headers correctly.

## 11. Scope and Implementation Limitations

The work completed under Feature 7 focuses on CDN-ready configuration, caching rules, browser security headers and automated offline tests.

The following distinctions are important:

- The cache policy and hosting configuration files have been added to the project.
- The automated offline test suite contains 14 tests.
- A successful offline test does not prove that a production CDN is working.
- The Nginx configuration has not been validated using `nginx -t`.
- The configuration has not been verified through a real CDN deployment.
- Actual response headers should be checked after deployment in the relevant hosting environment.

These limitations are stated to distinguish implemented configuration from deployment and live-environment verification.

## 12. Conclusion

Feature 7 – Faster and Safer Website Delivery introduces a structured approach to website caching and browser security.

It defines how different resources should be cached, provides configuration for supported hosting environments and includes automated tests for checking the configuration.

The overall goal is to support faster, more efficient and safer delivery of the DWMS website while keeping the implementation organised and maintainable.
