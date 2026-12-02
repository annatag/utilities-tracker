# Utilities Tracker: Manual Deploy Guide

Use this every time you change the code. Run all commands in Terminal on your Mac.

## 1. Go to the project folder

```
cd ~/Repos/utilities-tracker
```

## 2. Check what changed

```
git status
git diff
```

Make sure only the files you meant to change are listed.

## 3. Run the tests

```
npm test
```

All tests should pass. If one fails, don't deploy until it's fixed.

## 4. Check the JavaScript syntax (optional)

```
python3 -c "import re;s=open('public/index.html',encoding='utf-8').read();open('/tmp/check.js','w',encoding='utf-8').write('\n'.join(re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>',s,re.S)))" && node --check /tmp/check.js && echo OK
```

## 5. Test locally (optional)

```
npx wrangler pages dev public --functions functions
```

Open the address it prints, usually http://localhost:8788. Press Ctrl+C to stop.

## 6. Save the change in git

```
git add <changed files>
git commit -m "Short description of the change"
git push origin main
```

Committing first gives you a restore point.

## 7. Check the Cloudflare login

```
npx wrangler whoami
```

If it says you're not logged in, run:

```
npx wrangler login
```

## 8. Deploy

```
npx wrangler pages deploy public --project-name utilities-tracker
```

Wait for the URL it prints when it finishes.

## 9. Check the live site

- Open https://utilities-tracker.pages.dev and reload.
- The banner should say shared cloud storage is connected.
- Test the change you made. For example, mark a bill paid and check that you get one open row.
- If you touched finance code, check the Mortgage tab values.

## If something breaks

Roll back the code and redeploy:

```
git log --oneline -5
git checkout <last-good-commit> -- public functions
npx wrangler pages deploy public --project-name utilities-tracker
```

Or in the Cloudflare dashboard: Workers & Pages, then utilities-tracker, then Deployments. Select the previous working deployment and roll back there.

If you rolled back with git checkout, restore your working copy before the next commit:

```
git checkout HEAD -- public functions
```

## Data safety

A code rollback does not restore data. Keep the JSON backups the app downloads, and check the Mortgage and utility values after each deploy.
