Feature 7: Faster and Safer Website Delivery

Project: Distributed Waste Management System (DWMS)
Feature: CDN and Cache Headers
Contributor: TEMBUCK USLAR NGEH
Student ID: ICTU20251173
GitHub: @tembuckuslar
Contribution type: Implementation (IMP)

⸻

1. Introduction

When someone visits a website, their browser needs to download different files before displaying the page. These files can include pictures, styles, scripts, fonts, and other information.

If the browser has to download everything again every time someone visits the website, it can make the website slower and use more internet data.

Feature 7 was implemented to improve this experience in the Distributed Waste Management System.

The feature introduces rules that help browsers and website hosting services decide which files can be temporarily stored, how long they can be kept, and when they should be downloaded again.

It also introduces security instructions that help browsers handle website content more safely.

In simple terms, my work helps the DWMS website deliver its files more efficiently while applying additional browser security protections.

2. The Problem This Feature Solves

Imagine visiting the same website several times in one day.

Without suitable caching rules, your browser may repeatedly download files that have not changed. This can waste time and internet data.

There is another problem: not every file should be treated in the same way.

For example:

* A logo that rarely changes can be stored for a long time.
* The main webpage should be checked regularly for updates.
* Important API information should not be stored in a shared public cache.
* Security instructions should be provided to the browser when it receives website content.

My implementation addresses these differences by defining specific rules for different types of website resources.

3. Objectives of My Implementation

The objectives of Feature 7 are to:

1. Create a central set of rules for how website files should be stored and refreshed.
2. Allow files that rarely change, such as versioned images and scripts, to be stored for longer periods.
3. Ensure that important webpage files are checked for updates.
4. Prevent API responses from being stored in public caches.
5. Apply suitable caching rules to images, fonts, translations, and other website resources.
6. Provide configurations for different website hosting environments.
7. Create automated tests to check whether the configurations follow the intended rules.

These objectives describe the work completed for Feature 7. They are not the overall objectives of the DWMS project.

4. Understanding the Main Idea

Before looking at the implementation, it is useful to understand three simple terms.

4.1 What is caching?

Caching means keeping a temporary copy of a file so that it can be reused instead of downloading it again.

For example, imagine visiting a website and downloading its logo.

If the logo has not changed, your browser may use the saved copy the next time you visit. This can reduce loading time and unnecessary downloads.

4.2 What is a CDN?

CDN stands for Content Delivery Network.

A CDN is a system that helps deliver website files to users. It can keep copies of suitable files in different locations so that users can receive them more efficiently.

For example, a person accessing a website from Cameroon may receive suitable website files from a nearby CDN location rather than always requesting them from the original hosting server.

4.3 What are security headers?

Security headers are instructions sent by a website to a browser.

They help the browser understand how certain content should be handled.

For example, one of the headers in my implementation tells the browser not to guess the type of a file. This helps reduce certain types of browser security risks.

5. How My Implementation Works

My implementation uses rules to decide how different website files should be handled.

The process can be understood through the following diagram.

flowchart TD
    A[User visits the DWMS website] --> B[Browser requests website files]
    B --> C[Hosting service or CDN receives request]
    C --> D{What type of file is requested?}
    D -->|Images, scripts and styles| E[Use long-term caching rules]
    D -->|Main webpage| F[Check for updates regularly]
    D -->|API information| G[Do not store in public cache]
    D -->|Other supported files| H[Apply their specific caching rules]
    E --> I[File delivered to the browser]
    F --> I
    G --> I
    H --> I
    I --> J[User views the website]

The diagram shows how the system uses different rules depending on the requested file.

This means that every file is not treated identically. Each type of resource receives a rule that matches its purpose.

6. The Caching Rules I Created

I created a central configuration file named cache-policy.json.

This file defines how long different website resources can be stored and when they should be checked again.

The main rules are explained below.

Website resource	Rule	What it means
Main webpage	Revalidate immediately	Check whether an updated version is available before reusing the saved copy.
JavaScript and CSS assets	One year, if versioned by content	Keep unchanged versioned files for longer.
Service worker files	Revalidate immediately	Check for updates regularly.
Website manifest	One hour	Keep the file temporarily, then refresh it.
Images and fonts	30 days	Reuse suitable saved copies for a limited period.
Translations	One hour	Refresh language files periodically.
API responses	Do not store publicly	Prevent public shared caches from storing these responses.

Why are these rules important?

Consider a website logo.

If the logo has not changed, downloading it every time is unnecessary. A longer caching period can help the browser reuse the saved file.

Now consider the main webpage. It may change when the website is updated. It should therefore be checked regularly to avoid showing outdated content.

API information may contain data that should not be kept in a shared public cache. My policy therefore uses a private, no-store instruction for API paths.

These rules help balance website performance and the need for fresh information.

7. Security Improvements

In addition to caching, I implemented security headers.

These headers provide instructions that help browsers handle website content more safely.

The implementation includes:

Security header	Simple explanation
X-Content-Type-Options	Tells the browser not to guess a file’s content type.
X-Frame-Options	Restricts the website from being displayed inside frames on other websites.
Referrer-Policy	Controls how much referring-page information is shared when navigating to another location.
Permissions-Policy	Controls access to selected browser features such as the camera, microphone, and location.

These headers are defined in:

infrastructure/cdn/security-headers.conf

They are also applied through the relevant hosting configurations.

Important: These headers provide additional protection. They do not replace authentication, access control, secure application code, or a complete website security strategy.

8. Configuration Files Used

My implementation is organised into separate files. Each file has a particular responsibility.

File	What it does
infrastructure/cdn/cache-policy.json	Contains the central caching rules for different website resources.
infrastructure/cdn/_headers	Provides caching and security header rules in a format supported by hosting platforms such as Cloudflare Pages and Netlify.
infrastructure/cdn/nginx.conf	Provides an Nginx configuration for delivering website files and applying the relevant rules.
infrastructure/cdn/security-headers.conf	Defines the browser security headers used by the implementation.
tests/integration/cdn/test_cache_headers.py	Contains automated tests that check the caching and security configuration.
.readthedocs.yaml	Defines how the documentation is built and published on Read the Docs.
mkdocs.yml	Defines the MkDocs documentation website configuration.
docs/requirements.txt	Lists the Python packages required to build the documentation.

Why are there different configuration files?

Different hosting environments use different ways of applying caching and security instructions.

For example, a hosting platform may use a special headers file, while an Nginx server uses its own configuration format.

My implementation provides configurations for these environments so that the intended rules can be applied in the appropriate hosting setup.

9. How the Website Handles Different Requests

The following examples explain what the configuration is designed to do.

Example 1: Someone opens the DWMS website

The browser requests the main webpage.

The configuration tells it to check whether a newer version is available instead of relying indefinitely on an old saved copy.

This helps users receive website updates.

Example 2: Someone opens a website image

The browser requests an image or another suitable static file.

If the file is a versioned asset, the browser can keep a copy for a longer period.

This reduces the need to download the same unchanged file repeatedly.

Example 3: Someone requests API information

An API is a way for different parts of a software system to exchange information.

My configuration applies a private, no-store caching instruction to the specified API paths.

This tells caches not to store those responses publicly or retain them for later reuse.

It does not create API endpoints or implement the API itself.

10. How I Tested My Implementation

A configuration should not simply be created and assumed to be correct. It should also be checked.

For this reason, I added an automated test file:

tests/integration/cdn/test_cache_headers.py

The test file contains 14 offline automated tests.

The tests check whether:

* The required caching rules exist.
* The main webpage uses the intended revalidation policy.
* Service worker files are configured to be checked for updates.
* Versioned assets have the intended long-term caching rule.
* API paths use the private, no-store policy.
* Public static resources have appropriate rules.
* Security headers are included.
* The Nginx configuration follows the intended caching rules.
* The configuration files remain consistent with the central policy.

To run the tests from the project environment, use:

python3 -m unittest discover -s tests/integration/cdn -v

The command runs the tests and displays their results.

These tests check the configuration and policy. They do not prove that a live CDN has been deployed or that a real browser receives the expected headers from a production server.

11. What This Implementation Covers

My contribution focuses on the configuration and testing of CDN-related caching and browser security headers.

It includes:

* A central caching policy.
* Hosting-platform header configuration.
* Nginx configuration.
* Browser security header definitions.
* Automated offline tests.
* Technical documentation explaining the implementation.

What it does not claim to do

This contribution does not, by itself:

* Deploy a live CDN service.
* Create the DWMS application or its API endpoints.
* Prove that a production website is already receiving these headers.
* Replace the authentication and security controls of the wider DWMS application.

Actual deployment and live response verification require the appropriate hosting environment and runtime checks.

12. Conclusion

Feature 7 improves the way the Distributed Waste Management System is prepared to deliver its website files.

Before this implementation, there was a need for clearly defined rules explaining how different files should be stored, refreshed, and protected when delivered to users.

I addressed this by creating caching policies, hosting configurations, security header definitions, and automated tests.

The result is a documented and testable configuration that supports more efficient website delivery and additional browser security protections.

In simple terms, my contribution helps the DWMS website avoid unnecessary repeated downloads, handle updates appropriately, and provide browsers with useful security instructions.
