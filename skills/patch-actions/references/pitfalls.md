# What often goes wrong

- **Linux kernel:** one package rarely fixes every CVE in every distribution. Send the reader to the tracker. HWE kernels can close one flaw and open another.
- **Built-in kernel modules** on RHEL: a workaround needs a boot parameter and a restart.
- **sshd** takes the first value of a setting. Give the vendor's steps, not a line at the end of the file.
- **Windows:** the servicing stack update goes before the cumulative one on version 1607 and Server 2016. Check the end of extended support.
- **Workarounds that hold only for some settings,** such as the mod_rewrite rule for CVE-2024-4577, which covers three code pages only.
- **Changing encryption keys** without encrypting the data again makes the data unreadable.
- **New minor versions of libraries** can break things. Don't recommend a version newer than the fixed one without a reason.
- **A link that says "see the CVE"** in place of an address. Every line needs a link that opens.
