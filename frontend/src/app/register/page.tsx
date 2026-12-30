import Account from "@/components/account";

export const metadata = { title: "Register | FinEdge" };

export default async function Register({ searchParams }: { searchParams: Promise<{ type?: string }> }) {
  return <Account register individual={(await searchParams).type === "individual"} />;
}
