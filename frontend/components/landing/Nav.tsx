"use client";

import { motion } from "framer-motion";
import Link from "next/link";

import { Button } from "@/components/ui/button";

export function Wordmark({ className = "" }: { className?: string }) {
  return (
    <span className={`font-display text-lg font-bold tracking-tight ${className}`}>
      Music<span className="text-ember-hot">DNA</span>
    </span>
  );
}

export default function Nav() {
  return (
    <motion.header
      initial={{ opacity: 0, y: -12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1], delay: 0.9 }}
      className="fixed inset-x-0 top-0 z-nav"
    >
      <nav className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
        <Link href="/" className="rounded">
          <Wordmark />
        </Link>
        <div className="flex items-center gap-2">
          <Link href="/login">
            <Button variant="ghost" size="sm">
              Sign in
            </Button>
          </Link>
          <Link href="/signup">
            <Button size="sm">Map my universe</Button>
          </Link>
        </div>
      </nav>
    </motion.header>
  );
}
