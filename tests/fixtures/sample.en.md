# Chapter 1: The Big Picture {#ch-1}

## 1.1 Levels and Layers of Abstraction in a Linux System {#sec-1-1}

The command `ls -l /usr/bin` lists programs. The kernel sits between the hardware and user processes, and paths such as `/etc/fstab` or `/dev/sda1` must always stay left to right.

::: {.note}
**Note:** In this book, text shown in bold is what you type.
:::

```console
$ ⟪ls -l /dev/sda⟫
brw-rw---- 1 root disk 8, 0 Mar  2 09:59 /dev/sda
```

::: {.warning}
**Warning:** The `dd` command overwrites disk data without asking.
:::

| Command | Purpose |
|---|---|
| `cp` | Copy a file |
| `mv` | Move or rename |
