Khi viết stylesheet theo cú pháp SCSS, cách đánh dấu block và kết thúc khai báo nào hợp lệ?
A. Dùng thụt lề mà bỏ dấu chấm phẩy
B. Dùng ngoặc nhọn và chấm phẩy kiểu CSS
C. Dùng dấu hai chấm để mở và đóng block
D. Chỉ dùng dấu phẩy để kết thúc khai báo
Đáp án đúng: B

Trong Dart Sass, tệp _tokens.scss được nạp bởi entry.scss nhưng không nên phát sinh CSS riêng; vai trò của dấu gạch dưới là gì?
A. Đánh dấu file phải được xuất CSS riêng biệt
B. Đánh dấu partial không build CSS riêng
C. Chỉ cho phép import bằng CSS thuần
D. Đánh dấu file chứa duy nhất comment và map
Đáp án đúng: B

Khi chuyển từ Sass @import sang @use "colors", nên truy cập biến $primary trong module như thế nào?
A. Viết $primary trực tiếp trong mọi file SCSS
B. Viết global.$primary trong tất cả stylesheet
C. Viết this.$primary trên selector đang dùng
D. Viết colors.$primary theo namespace module
Đáp án đúng: D

Một thư viện Sass tạo file index.scss để công bố mixin từ _buttons.scss cho nơi khác dùng @use; chỉ thị nào hỗ trợ?
A. Dùng @forward "buttons" từ file index.scss
B. Dùng @extend "buttons" ở file index.scss
C. Dùng @include "buttons" ở file index.scss
D. Dùng @return "buttons" ở file index.scss
Đáp án đúng: A

Dart Sass có module khai báo $radius: 8px !default; muốn đổi thành 12px tại lần nạp đầu, chọn cách nào?
A. Dùng @use "theme" as ($radius: 12px)
B. Dùng @forward "theme" at ($radius: 12px)
C. Dùng @extend "theme" with ($radius: 12px)
D. Dùng @use "theme" with ($radius: 12px)
Đáp án đúng: D

Một SCSS mixin tạo nhiều khai báo CSS và được dùng trong selector .card; cú pháp gọi nào phù hợp?
A. Dùng @include rounded(8px) trong .card
B. Dùng @return rounded(8px) trong .card
C. Dùng @forward rounded(8px) trong .card
D. Dùng @at-root rounded(8px) trong .card
Đáp án đúng: A

Khi cần một phép tính Sass nhận tham số và trả giá trị màu để gán cho background, cấu trúc nào phù hợp?
A. Định nghĩa @mixin có @include trả màu
B. Định nghĩa @extend có @return trả màu
C. Định nghĩa @forward có @include trả màu
D. Dùng @function có @return trả màu
Đáp án đúng: D

Một nhóm chuyển @mixin dùng lặp đi lặp lại sang @extend ở Dart Sass; khác biệt chính đối với CSS kết quả là gì?
A. @extend luôn sao chép declaration từng lần
B. @extend tự tạo CSS custom property mới
C. @extend thường kết hợp selector cùng rule
D. @extend tự chia stylesheet ra nhiều file
Đáp án đúng: C

Một chủ đề cần đổi màu bằng JavaScript sau khi trang tải; loại biến nào có thể được trình duyệt đánh giá lại lúc chạy?
A. Biến Sass như $accent lúc biên dịch
B. CSS variable var(--accent) lúc chạy
C. Sass map khai báo trong _tokens.scss
D. Sass function được gọi từ @use
Đáp án đúng: B

Trong Dart Sass 1.80 trở lên, khi bảo trì SCSS cũ đang dùng Sass @import, định hướng nào phù hợp?
A. Giữ @import vì vẫn là cú pháp khuyến nghị
B. Đổi toàn bộ @import thành CSS @media rule
C. Đổi @import thành @extend cho mọi module
D. Chuyển dần sang module @use và @forward
Đáp án đúng: D

Trong pipeline CSS, điểm khác nhau quan trọng giữa PostCSS và Sass compiler là gì?
A. PostCSS chỉ chạy được cú pháp Sass có mixin
B. PostCSS luôn tạo class hash cho CSS Modules
C. PostCSS áp plugin trên cây CSS đã parse
D. PostCSS chỉ phát sinh CSS từ JSX template
Đáp án đúng: C

Một dự án đổi Browserslist sang hỗ trợ cả trình duyệt cũ; plugin PostCSS nào thường thêm prefix dựa trên mục tiêu đó?
A. cssnano đọc dữ liệu hỗ trợ trình duyệt
B. postcss-import đọc dữ liệu hỗ trợ trình duyệt
C. Autoprefixer đọc dữ liệu hỗ trợ trình duyệt
D. Stylelint đọc dữ liệu hỗ trợ trình duyệt
Đáp án đúng: C

Sau khi chạy Autoprefixer, một tính năng JS mới vẫn không hoạt động trên Safari cũ; nhận định nào đúng?
A. Không polyfill các API JavaScript ở runtime
B. Autoprefixer đã tự polyfill toàn bộ JS mới
C. Autoprefixer chỉ xử lý API DOM khi build CSS
D. Autoprefixer tự chuyển JSX thành ES5 an toàn
Đáp án đúng: A

Bộ CSS production có nhiều khoảng trắng và khai báo trùng có thể tối ưu; plugin nào tập trung thu gọn CSS đầu ra?
A. Autoprefixer xử lý tối ưu và minify CSS
B. cssnano xử lý tối ưu và minify CSS
C. postcss-import xử lý tối ưu và minify CSS
D. postcss-scss xử lý tối ưu và minify CSS
Đáp án đúng: B

Một CSS file có @import "./base.css"; muốn gom file local vào luồng PostCSS trước bước prefix, plugin nào thường dùng?
A. postcss-import xử lý import trong build
B. postcss-scss xử lý import trong build
C. postcss-nesting xử lý import trong build
D. postcss-preset-env chỉ nối file import
Đáp án đúng: A

Một pipeline dùng Autoprefixer và cssnano; thứ tự thông dụng nào giữ prefix rồi tối ưu bản CSS cuối?
A. Chạy cssnano rồi bỏ luôn bước Autoprefixer
B. Chạy Autoprefixer rồi minify bằng cssnano
C. Chạy Stylelint thay cho cả hai plugin này
D. Chạy CSS Modules để tự thêm vendor prefix
Đáp án đúng: B

Trong CSS Modules, file Button.module.css có .root; import styles vào component thường trả gì cho styles.root?
A. Tên class được ánh xạ qua module khi build
B. Tên class global bắt buộc luôn là root
C. Một đối tượng CSSStyleDeclaration ở runtime
D. Một style inline được gắn sẵn vào DOM
Đáp án đúng: A

Trong CSS Modules, selector nào giúp chỉ định .reset là tên global thay vì bị ánh xạ local?
A. Viết :local(.reset) trong CSS Module
B. Viết :root(.reset) trong CSS Module
C. Viết :global(.reset) trong file module
D. Viết :host(.reset) trong CSS Module
Đáp án đúng: C

Khi CSS Modules có .primary { composes: base; }, giá trị export của primary thường mang điều gì?
A. Khai báo JS class kế thừa từ base
B. Một keyframe CSS gắn vào primary
C. Một CSS variable được tạo từ base
D. Danh sách class chứa primary cùng base
Đáp án đúng: D

Hai component đều dùng .title trong hai CSS Modules riêng và không bị đụng selector; nguyên nhân chính là gì?
A. Trình duyệt tự bật Shadow DOM cho từng file
B. Class được ánh xạ trong phạm vi từng module
C. CSS Modules luôn viết thêm !important vào rule
D. CSS Modules thay cả hai selector bằng :host
Đáp án đúng: B

Một developer viết className="button" thay vì className={styles.button} với CSS Modules; lỗi phổ biến nào xuất hiện?
A. Chuỗi gốc tự kích hoạt module toàn cục
B. JSX tự chuyển button sang component name
C. Chuỗi gốc không khớp class được build ánh xạ
D. CSS Modules tự loại luôn mọi thuộc tính class
Đáp án đúng: C

Với Tailwind CSS v4 tích hợp Vite, cấu hình nào phù hợp để build tiện ích và import style?
A. Chỉ thêm autoprefixer và @import "bootstrap"
B. Cài @tailwindcss/vite, import "tailwindcss"
C. Chỉ cài sass rồi @use "tailwindcss" ở SCSS
D. Chỉ bật cssnano rồi @source "tailwindcss"
Đáp án đúng: B

Trong Tailwind CSS v4, khai báo @theme { --color-brand-500: ... } giúp dùng class nào?
A. Dùng bootstrap-bg-brand-500 từ token đó
B. Dùng color-brand-500 trực tiếp trên mọi node
C. Dùng bg-brand-500 từ theme token đó
D. Dùng css-brand-500 từ khóa theme đó
Đáp án đúng: C

Một component Tailwind CSS v4 tạo class bằng phép nối "bg-" + color + "-500"; vì sao CSS có thể thiếu?
A. Bộ biên dịch bỏ mọi class có dấu gạch nối
B. Chỉ class dạng CSS Module mới được xuất CSS
C. Tailwind luôn chỉ đọc tệp có đuôi .css
D. Scanner không thấy class hoàn chỉnh
Đáp án đúng: D

Thư viện UI nằm trong node_modules mặc định bị Tailwind v4 bỏ qua lúc quét; muốn đăng ký nguồn đó làm gì?
A. Dùng @source trỏ tới thư mục thư viện UI
B. Dùng @theme trỏ tới thư mục thư viện UI
C. Dùng @apply trỏ tới thư mục thư viện UI
D. Dùng @variant trỏ tới thư mục thư viện UI
Đáp án đúng: A

Trong Tailwind CSS v4, class md:flex trên một phần tử dự kiến hoạt động ở điều kiện nào?
A. Chỉ dưới breakpoint md theo mobile-first
B. Áp dụng từ breakpoint md trở lên
C. Chỉ tại đúng một chiều rộng bằng md
D. Chỉ khi trỏ chuột tại breakpoint md
Đáp án đúng: B

Với mặc định của Tailwind CSS v4, dark:bg-slate-900 thường áp dụng khi nào?
A. Người dùng thêm class dark lên body mặc định
B. Trình duyệt tắt mọi CSS custom property
C. Media query hệ thống yêu cầu giao diện tối
D. JavaScript tự đặt data-bs-theme="dark"
Đáp án đúng: C

Muốn dùng chiều rộng tùy chọn 18rem trong Tailwind CSS v4 mà không thêm token theme, cú pháp utility nào đúng?
A. Dùng w-(18rem) dưới dạng arbitrary value
B. Dùng width[18rem] thay cho class utility
C. Dùng w-[18rem] dưới dạng arbitrary value
D. Dùng w-18rem mặc định từ mọi theme
Đáp án đúng: C

Một dự án Tailwind CSS v4 muốn tái sử dụng utility trong rule CSS .badge thay vì lặp HTML class; chỉ thị nào phù hợp?
A. Viết @source font-bold px-2 trong .badge
B. Viết @theme font-bold px-2 trong .badge
C. Viết @forward font-bold px-2 trong .badge
D. Viết @apply font-bold px-2 trong .badge
Đáp án đúng: D

Khi dùng Tailwind CSS v4 với @import "tailwindcss" source(none), làm sao chỉ quét đường dẫn mình chỉ định?
A. Đăng ký các đường dẫn qua @source tường minh
B. Khai báo danh sách đường dẫn trong Sass map
C. Đặt class trong config Bootstrap Sass mặc định
D. Thêm file .browserslistrc chứa đường dẫn
Đáp án đúng: A

Bootstrap 5.3 có hệ grid 12 cột; .col-md-6 trong một .row chiếm bao nhiêu chiều ngang ở md trở lên?
A. Chiếm 6 trên 10 cột, tương đương 60%
B. Chiếm 6 trên 16 cột, tương đương 37%
C. 6 trên 12 cột, tương đương 50% chiều rộng
D. Chiếm 6 trên 6 cột, tương đương 100%
Đáp án đúng: C

Trong Bootstrap 5.3, class .col-md-6 bắt đầu có hiệu lực từ độ rộng viewport nào?
A. Từ 768px trở lên theo breakpoint md
B. Từ 576px trở lên theo breakpoint sm
C. Từ 992px trở lên theo breakpoint lg
D. Từ 1200px trở lên theo breakpoint xl
Đáp án đúng: A

Với mã nguồn Sass của Bootstrap 5.3, muốn đổi màu $primary mặc định khi build nên làm thế nào?
A. Gán $primary sau khi phát hành bootstrap.css
B. Gán $primary trước khi nạp Sass Bootstrap
C. Chỉ đổi thuộc tính className ở JavaScript
D. Chỉ thêm data-bs-theme mà không build lại
Đáp án đúng: B

Bootstrap 5.3 cho đổi giao diện sáng/tối bằng cách đặt thuộc tính nào trên phần tử gốc?
A. data-bs-mode="dark" cho cơ chế color mode
B. data-theme-mode="dark" cho cơ chế color mode
C. theme-bootstrap="dark" cho cơ chế color mode
D. data-bs-theme="dark" cho color mode
Đáp án đúng: D

Một trang chỉ dùng class .btn và .btn-primary của Bootstrap 5.3; thành phần nào phải nạp để có giao diện nút?
A. Nạp riêng JavaScript Modal của Bootstrap
B. Nạp Bootstrap Icons thay stylesheet
C. Nạp stylesheet Bootstrap chứa rule nút
D. Nạp Popper mà không cần Bootstrap CSS
Đáp án đúng: C

Nút data-bs-toggle="modal" trên Bootstrap 5.3 không mở hộp thoại dù CSS đã hiện; thành phần nào thường còn thiếu?
A. Sass map chỉ chứa màu của plugin modal
B. Stylelint config cho phép đọc plugin modal
C. Browserslist thêm prefix vào plugin modal
D. Bootstrap JavaScript thực thi modal
Đáp án đúng: D

Stylelint nhận file CSS nhưng không có rule nào bật nên bỏ lọt hex sai; cấu hình nào cần bổ sung?
A. Bật plugin Autoprefixer thay cho rule
B. Bật Sass @use thay cho config rule
C. Bật CSS Modules thay cho config rule
D. Bật color-no-invalid-hex hoặc preset phù hợp
Đáp án đúng: D

Muốn Stylelint kiểm tra SCSS với các rule riêng cho Sass, cấu hình nào nên dùng?
A. extends: ["stylelint-config-standard-scss"]
B. extends: ["postcss-preset-env"]
C. extends: ["@tailwindcss/vite"]
D. extends: ["bootstrap/dist/css"]
Đáp án đúng: A

Một nhóm muốn lint SCSS bằng Stylelint mà parser CSS chuẩn báo lỗi với cú pháp $variable; option nào thích hợp?
A. Dùng moduleResolution: "bundler" cho SCSS
B. Dùng customSyntax: "postcss-scss" cho SCSS
C. Dùng declarationMap: true cho SCSS
D. Dùng browserslist: "defaults" cho SCSS
Đáp án đúng: B

Pipeline build dùng SCSS, vendor prefixes và CSS minifier; thứ tự nào hợp lý để tạo CSS phân phối?
A. Biên dịch Sass, Autoprefixer rồi minify
B. Minify SCSS, bỏ bước Sass, rồi Autoprefixer
C. Chạy CSS Modules thay Sass, rồi bỏ prefix
D. Chạy Stylelint thay cho Sass và minifier
Đáp án đúng: A
