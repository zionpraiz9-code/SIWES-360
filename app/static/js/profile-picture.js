document.querySelectorAll("[data-profile-picture-form]").forEach((form) => {
  const input = form.querySelector("[data-profile-picture-input]");
  const previewRow = form.querySelector("[data-profile-picture-preview-row]");
  const preview = form.querySelector("[data-profile-picture-preview]");
  const submit = form.querySelector(".profile-picture-submit");

  if (!input || !previewRow || !preview || !submit) {
    return;
  }

  submit.hidden = true;
  let previewUrl = null;
  input.addEventListener("change", () => {
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
      previewUrl = null;
    }

    const [file] = input.files;
    if (!file) {
      previewRow.hidden = true;
      submit.hidden = true;
      preview.removeAttribute("src");
      return;
    }

    previewUrl = URL.createObjectURL(file);
    preview.src = previewUrl;
    previewRow.hidden = false;
    submit.hidden = false;
  });

  form.addEventListener("submit", () => {
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
    }
  });
});