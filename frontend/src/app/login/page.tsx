"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Form, ghost, Panel } from "@/components/ui";
import { api } from "@/lib/api";

export default function Login() {
  const router = useRouter();
  const client = useQueryClient();
  const [register, setRegister] = useState(false);
  return (
    <main className="mx-auto flex min-h-screen max-w-lg flex-col justify-center gap-5 p-5">
      <div className="text-center">
        <p className="text-sm font-semibold text-accent">AINexusOps</p>
        <h1 className="text-3xl font-bold">FinEdge</h1>
        <p className="text-muted">{register ? "Create your organization" : "Sign in to manage cards and loans"}</p>
      </div>
      <Panel>
        <Form
          key={String(register)}
          reset={false}
          submit={register ? "Create organization" : "Sign in"}
          fields={[
            ...(register
              ? [
                  { name: "organization_name", label: "Organization name" },
                  { name: "full_name", label: "Your name" },
                ]
              : []),
            { name: "email", label: "Email", type: "email" as const },
            { name: "password", label: register ? "Password (10+ characters)" : "Password", type: "password" as const },
          ]}
          onSubmit={async (values) => {
            await api(register ? "/auth/register" : "/auth/login", values);
            client.clear();
            router.push("/overview");
          }}
        />
      </Panel>
      <button type="button" className={ghost} onClick={() => setRegister(!register)}>
        {register ? "I already have an account" : "Register a new organization"}
      </button>
    </main>
  );
}
