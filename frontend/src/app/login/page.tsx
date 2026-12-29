"use client";

import { useActionState, useState } from "react";
import { Brand } from "../../components/AdminHeader";
import { authenticate } from "../../lib/api";

export default function LoginPage() {
  const [register, setRegister] = useState(false);
  const [error, action, pending] = useActionState(authenticate, "");
  return (
    <main className="admin login">
      <div className="authBox">
        <section className="authArt">
          <Brand />
          <h1>
            Xếp ca theo
            <br />
            lịch học.
          </h1>
          <p>Quản lý lịch rảnh, phân ca và chia sẻ lịch tuần với cả nhóm.</p>
          <div aria-hidden="true" className="illustration">
            <div>
              <span />
              <span />
              <span />
              <span />
              <span />
              <span />
              <span />
            </div>
            {[1, 2, 3].map((n) => (
              <div key={n}>
                <i />
                <b />
                <b />
              </div>
            ))}
          </div>
        </section>
        <form action={action}>
          <h2>{register ? "Tạo tài khoản" : "Đăng nhập"}</h2>
          <p>Không gian quản lý cửa hàng</p>
          <input type="hidden" name="mode" value={register ? "register" : "login"} />
          <label>
            Email
            <input
              type="email"
              name="email"
              required
              autoComplete="email"
              placeholder="ban@cuahang.vn"
            />
          </label>
          <label>
            Mật khẩu
            <input
              type="password"
              name="password"
              minLength={8}
              maxLength={256}
              required
              autoComplete={register ? "new-password" : "current-password"}
              placeholder="Tối thiểu 8 ký tự"
            />
          </label>
          {error && <p role="alert">{error}</p>}
          <button className="primary" disabled={pending}>
            {pending ? "Đang xử lý…" : register ? "Đăng ký" : "Đăng nhập"}
            <span aria-hidden="true">→</span>
          </button>
          <button
            className="plain"
            type="button"
            disabled={pending}
            onClick={() => setRegister(!register)}
          >
            {register ? "Đã có tài khoản? Đăng nhập" : "Chưa có tài khoản? Đăng ký"}
          </button>
        </form>
      </div>
    </main>
  );
}
