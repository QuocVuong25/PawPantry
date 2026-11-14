function formatThousands(value) {
  const digits = value.replace(/\D/g, '');
  return digits.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
}

document.querySelectorAll('[data-vnd="true"]').forEach(function (input) {
  input.value = formatThousands(input.value);
  input.addEventListener('input', function () {
    const position = input.selectionStart;
    const before = input.value.slice(0, position).replace(/\D/g, '').length;
    input.value = formatThousands(input.value);

    let cursor = 0;
    let digitsSeen = 0;
    while (cursor < input.value.length && digitsSeen < before) {
      if (/\d/.test(input.value[cursor])) digitsSeen += 1;
      cursor += 1;
    }
    input.setSelectionRange(cursor, cursor);
  });
});

const imageInput = document.querySelector('input[name="image"]');
const imagePreview = document.querySelector('.image-preview');

if (imageInput && imagePreview) {
  imageInput.addEventListener('input', function () {
    imagePreview.hidden = !imageInput.value;
    imagePreview.src = imageInput.value;
  });
  imagePreview.addEventListener('error', function () {
    imagePreview.hidden = true;
  });
  imagePreview.addEventListener('load', function () {
    imagePreview.hidden = false;
  });
}
