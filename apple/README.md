# iPhone, iPad and Mac

tsfw-kit itself runs on Linux. Apple doesn't let anything like it run on an
iPhone: no app can run in the background, change the firewall or look at the
phone's files. But iOS and macOS have their own versions of most of the kit's
layers, and this guide sets them up and locks them as far as Apple allows.

| tsfw-kit on Linux | On an iPhone or iPad | On a Mac |
|---|---|---|
| Browser policies: adult sites blocked, no private windows | Screen Time's **Limit Adult Websites** (Safari and every browser built on Apple's engine; Safari's Private Browsing goes away) | The same, in Screen Time on the Mac |
| DNS lock (Cloudflare Families) | The **tsfw-kit profile**: every app's DNS goes to Families over HTTPS | The same profile |
| Cloud browsers and proxies (browser.lol and similar) | Screen Time's **Never Allow** list, or on a supervised phone the profile's list | Screen Time's Never Allow list |
| No VPNs, Tor or unfiltered browsers | No app installs without the Screen Time passcode; on a supervised phone, no VPNs can be added at all | A standard (non-admin) account for daily use |
| nsfw-guard (explicit videos on disk) | **Sensitive Content Warning** blurs nudity in Messages, AirDrop, FaceTime and apps that use it (it blurs; it doesn't delete) | The same, on macOS 14 and later |
| Locked, no uninstaller | The **Screen Time passcode**, kept by someone you trust; on a supervised phone, a profile that can't be removed | The admin password, kept by someone you trust |

**Who keeps the passcode matters most.** Every setting below can be undone by
whoever knows the Screen Time passcode (or, on a Mac, the admin password). If
that's you, the blocks are one tap away. Ask someone you trust (a friend,
partner, mentor) to choose it, type it in themselves, and keep it.

There are three setups, from simplest to strongest:

1. [An iPhone or iPad, without a Mac](#1-an-iphone-or-ipad-without-a-mac): Screen Time and the DNS profile. Anyone can do it, in about 15 minutes.
2. [A supervised iPhone or iPad, set up from a Mac](#2-a-supervised-iphone-or-ipad-set-up-from-a-mac): the profile can't be removed, and VPNs can't be added. It needs a Mac for an hour, and it erases the phone (you restore it from a backup).
3. [A Mac](#3-a-mac): Screen Time, the DNS profile and a standard account.

---

## 1. An iPhone or iPad, without a Mac

### Before you start

- **Turn off iCloud Private Relay** (Settings → your name → iCloud → Private
  Relay). It sends Safari's traffic through Apple's relays, around your DNS
  settings. You'll lock it off in step 5.
- **Remove browsers and VPN apps you don't need.** Once app installs are
  locked, nothing new can come in, but what's already there stays.
- If you're in the EU, some browsers there can use their own engine instead of
  Apple's, and Screen Time's filter may not reach them. Keep to Safari if you can.

### 1. Install the DNS profile

On the iPhone, open this link **in Safari**:

    https://thegodtune.github.io/tsfw-kit/tsfw-kit.mobileconfig

Tap **Allow**, then go to **Settings → Profile Downloaded → Install**, and enter
the phone's passcode. (If Safari saves the file to Downloads instead, open the
Files app → Downloads and tap it, then carry on in Settings.) (The profile shows as "Not Verified" because it isn't
signed by a company. That's expected.)

From now on, every app's DNS goes to Cloudflare Families over an encrypted
connection: adult sites don't resolve and search engines are kept to
SafeSearch, on Wi-Fi and mobile data alike.

You can also make the file yourself on any computer with Python
(`apple/make-profile.py`) and send it to the phone, for example by email.
Tap the attachment in the Mail app, or save it to Files and tap it there.

### 2. Turn on Screen Time, with a passcode someone else keeps

Settings → **Screen Time** → turn it on → **This is My iPhone**.

Then **Lock Screen Time Settings** (on older iOS: **Use Screen Time
Passcode**). Hand the phone to the person who will keep the passcode, and let
them type it.

iOS then asks for an **Apple Account for passcode recovery**. Whoever's
account goes in here can reset the passcode. **Use the keeper's Apple
Account, not your own**, or you could reset it yourself.

### 3. Block adult sites and cloud browsers

Screen Time → **Content & Privacy Restrictions** → turn it on →
**App Store, Media, Web & Games** → **Web Content** → **Limit Adult Websites**.

Under **Never Allow**, add the cloud browsers and bypass sites. They show any
site from someone else's server, out of the DNS filter's sight. At least these:

    browser.lol      browserling.com   hyperbeam.com    neverinstall.com
    rollapp.com      mighty.app        kasmweb.com      apporto.com
    send.win         shells.com        turbo.net        puter.com
    now.gg           cloudmosa.com     puffin.com       appetize.io
    redfinger.com    ugphone.com       geelark.com      vmoscloud.com

(The kit's full list, with the reason for each, is in
[`components/dns-guard/extra-block.txt`](../components/dns-guard/extra-block.txt).)

This filter works inside Safari and the browsers built on Apple's engine.
Unlike the DNS profile, it keeps working even if a VPN or another DNS is
switched on, and only the Screen Time passcode turns it off.

### 4. Stop new apps (VPNs, other browsers)

Content & Privacy Restrictions → **iTunes & App Store Purchases**:

- **Installing Apps: Don't Allow**. Anything new then needs the keeper's
  passcode, so a VPN app or another browser can't just be added.

### 5. Lock the rest

Still in Content & Privacy Restrictions, under **Allow Changes**:

- **Account Changes: Don't Allow**. This keeps iCloud settings (Private
  Relay among them) as they are.
- **Passcode Changes** and **Cellular Data Changes**: Don't Allow.

### 6. Blur explicit images

Settings → **Privacy & Security** → **Sensitive Content Warning**: on, for
every app listed. Detection happens on the phone itself; nothing is sent
anywhere.

### 7. Check it

In Safari, try an adult site and browser.lol: both should be blocked. A
normal site should load. In Settings → General → **VPN & Device Management**,
the tsfw-kit profile should be listed.

### What this can't stop, without supervision

Apple lets whoever knows the **phone's passcode** remove a profile they
installed themselves, and add a VPN by hand in Settings. Either one takes the
DNS layer away. Screen Time's adult-site filter and Never Allow list still
hold, because only the Screen Time passcode turns them off. A supervised
phone (setup 2) closes both gaps.

---

## 2. A supervised iPhone or iPad, set up from a Mac

Supervision is how schools and companies manage iPhones. A supervised phone
accepts settings no ordinary phone does: a profile that can't be removed, a
DNS setting that can't be switched off, no VPNs, no new profiles, no "Erase
All Content and Settings". It's set up once, from a Mac, with Apple's free
**Apple Configurator**. **It erases the phone**: make a backup first and
restore it at the end.

You need a Mac (borrowed is fine; you don't need it afterwards), a USB cable,
and an iCloud backup of the phone (Settings → your name → iCloud → iCloud
Backup → Back Up Now).

### 1. Make the profile

On any computer with Python (the Mac has it), in a copy of this repository:

    python3 apple/make-profile.py --supervised --removal-password 'CHOSEN-BY-THE-KEEPER'

This writes `tsfw-kit-supervised.mobileconfig` with:

- DNS to Cloudflare Families, which can't be switched off.
- Apple's adult-site filter, with the kit's cloud browsers and bypass sites never allowed.
- No VPNs can be added, no other profiles installed, no erasing from
  Settings, no iCloud Private Relay, and no explicit music or video.
- A profile that can be removed only with the removal password.

Without `--removal-password`, it can't be removed at all; only erasing and
restoring the phone takes it off.

Add `--no-app-installs` to stop all app installs too. Leave it out if you'd
rather use Screen Time's **Installing Apps** setting, as in setup 1.

The removal password sits inside the file as plain text, so **let the keeper
choose it and make the file**, and delete the file afterwards.

### 2. Supervise the phone

1. On the Mac, install **Apple Configurator** from the Mac App Store.
2. Connect the iPhone with the cable, unlock it, and tap **Trust**.
3. In Apple Configurator, select the phone → **Prepare** → **Manual
   Configuration**.
4. Tick **Supervise devices**. **Untick "Allow devices to pair with other
   computers"**. This way no other computer can take over or back up the
   phone.
5. Skip device enrollment (no MDM server). Create an organization when asked;
   any name will do.
6. Choose which setup screens to show (show at least Restore, so you can
   restore your backup), then click **Prepare**. The phone is erased.
7. On the phone, go through setup, **restore from your iCloud backup**, and
   sign in.

### 3. Install the profile

Back in Apple Configurator, with the phone connected: select it → **Add** →
**Profiles** → choose `tsfw-kit-supervised.mobileconfig`. Then delete the
file from the Mac.

### 4. Then Screen Time, as in setup 1

Steps 2 to 6 of setup 1 still apply (passcode with the keeper, Installing Apps,
Sensitive Content Warning). The profile handles DNS, the web filter, VPNs and
Private Relay.

### What's left

Erasing the phone from a computer in recovery mode still works. It removes
the supervision along with everything else, which is deliberate, slow
effort, like reinstalling a Linux machine. Afterwards Apple's Activation Lock
asks for the Apple Account password.

---

## 3. A Mac

macOS can't run tsfw-kit either, but the same pieces work there.

1. **Two accounts.** Use a **standard** account day to day. The admin account's
   password goes to the keeper (System Settings → Users & Groups). A standard
   account can't remove profiles or change system settings.
2. **The DNS profile.** Download
   `https://thegodtune.github.io/tsfw-kit/tsfw-kit.mobileconfig`, open it, then
   System Settings → **Privacy & Security** → **Profiles** (on older macOS,
   **Profiles** in System Settings) → **Install**. Removing it needs the admin
   password.
3. **Screen Time for the standard account**, with a passcode the keeper
   chooses: Content & Privacy → **Limit Adult Websites**, plus the **Never
   Allow** list from setup 1.
4. **Turn off iCloud Private Relay** (System Settings → your name → iCloud).
5. **Other browsers.** Screen Time's web filter is surest in Safari. Remove
   other browsers. In any you keep, turn off their own "secure DNS" setting,
   so they use the profile's DNS (for example Chrome: Settings → Privacy and
   security → Security → Use secure DNS: off).
6. **Sensitive Content Warning** (macOS 14 and later): System Settings →
   Privacy & Security → Sensitive Content Warning.

A Mac can also run Apple Configurator for setup 2, to supervise an iPhone.
