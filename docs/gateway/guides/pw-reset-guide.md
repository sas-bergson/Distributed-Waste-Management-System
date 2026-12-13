# Reset a forgotten password (Feature 13)

## What you will do

## Before you start

### What you need

### Start the gateway and its database

### Create a test citizen

## Step 1: ask for a reset

### Send the request

### Read the answer: why it never says whether the email exists

## Step 2: get the reset token

## Step 3: choose a new password

### Send the token and the new password

### Recognise a successful reset

## Step 4: log in with the new password

## When something goes wrong

### 401: invalid, expired or already used token

### 400: invalid or missing fields

### The token never arrives

## How the reset keeps accounts safe

### One token, one use, fifteen minutes

### Only a fingerprint of the token is stored

### A new request cancels the previous token

### Sessions opened before the reset

## Check your work with the tests

## Related
