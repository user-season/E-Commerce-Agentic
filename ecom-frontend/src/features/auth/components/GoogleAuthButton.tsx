type Props = { onDemoClick: () => void };
export function GoogleAuthButton({ onDemoClick }: Props) {
  return (
    <button className="auth-google" type="button" onClick={onDemoClick}>
      <span className="auth-google-mark" aria-hidden="true">
        G
      </span>{" "}
      Tiếp tục với Google
    </button>
  );
}
