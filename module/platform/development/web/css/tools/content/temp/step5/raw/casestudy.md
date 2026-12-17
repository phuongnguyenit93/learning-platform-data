Một dự án thương mại có hơn ba mươi file SCSS dùng @import và trùng tên biến màu toàn cục; bạn sẽ thiết kế kế hoạch chuyển sang @use và @forward sao cho từng thành phần giữ được API chủ đề và không nhân đôi CSS đầu ra như thế nào?
Một thư viện giao diện xuất mixin cho đội ứng dụng nhưng không muốn lộ các biến tính toán nội bộ; bạn sẽ tổ chức các file Sass module, namespace và @forward để bảo vệ ranh giới public/private ra sao?
Một nhóm chuyển một entry SCSS lớn từ @import sang @use rồi nhận lỗi không tìm thấy mixin; bạn sẽ lần theo phạm vi namespace, thứ tự nạp và cách gọi mixin để xác định chỗ cần sửa như thế nào?
Hai bộ component riêng cùng khai báo biến $spacing và được dùng trong một trang; bạn sẽ tổ chức @use với các namespace để tránh xung đột và kiểm chứng CSS của từng component ra sao?
Một module theme sử dụng biến !default nhưng được @use trước khi ứng dụng áp cấu hình tùy chỉnh; bạn sẽ xác định trình tự @use with và giới hạn cấu hình module sau lần nạp đầu như thế nào?
Một package SCSS có entry point @forward nhiều partials và một partial dùng mixin từ file khác; bạn sẽ thiết kế quan hệ @use nội bộ để module hoạt động độc lập mà không phụ thuộc file import ở caller ra sao?
Một monorepo Sass có hai đường dẫn khác nhau cùng trỏ tới stylesheet module; bạn sẽ xác định hành vi nạp một lần, CSS phát sinh và nguy cơ trùng nội dung do cấu hình load paths như thế nào?
Một website cũ còn sử dụng global built-in Sass functions và xuất cảnh báo deprecation khi nâng Dart Sass; bạn sẽ phân loại chỗ cần đổi sang các module sass:* và kiểm thử output thế nào?
Một team dùng @import trong Sass và @import trong CSS cùng một file, rồi nhầm tất cả đều được xử lý ở compile time; bạn sẽ phân biệt hai cơ chế và truy nguồn CSS tải ở trình duyệt ra sao?
Một component dùng @include của mixin chưa được @use trong file hiện tại nhưng build cũ vẫn chạy nhờ biến global; bạn sẽ thiết kế phép thử độc lập từng stylesheet để phát hiện phụ thuộc ngầm như thế nào?
Một hệ thống nhúng SCSS từ thư viện thứ ba chưa chuyển module system, trong khi mã dự án dùng @use; bạn sẽ lập phương án chuyển tiếp tránh sửa trực tiếp vendor source và giảm cảnh báo như thế nào?
Một team muốn tái xuất một số Sass variables dưới tên mới cho dự án khác dùng nhưng giữ các mixin còn lại là nội bộ; bạn sẽ cân nhắc @forward show/hide/prefix và viết test compile cho API ra sao?
Một thiết kế theme có import vòng giữa các partials khiến build thất bại sau tái cấu trúc; bạn sẽ vẽ dependency graph và di chuyển tokens, functions, mixins sang module ít phụ thuộc như thế nào?
Một tổ chức muốn chia sẻ Sass utilities giữa các ứng dụng nhưng mỗi ứng dụng có bảng màu riêng; bạn sẽ thiết kế entrypoint cấu hình và đối chiếu thứ tự nạp để tránh vô tình khóa theme chung ra sao?
Một bản nâng cấp thư viện Sass làm biến public đổi tên nhưng trang cũ chỉ phát hiện khi build lỗi; bạn sẽ tổ chức compatibility layer qua @forward và kiểm thử consumer SCSS như thế nào?
Một hệ thống thiết kế cần tạo các biến thể button theo màu có trong Sass map, nhưng một số màu chỉ dành cho trạng thái lỗi; bạn sẽ dùng @each, map access và mixin để sinh đúng selector và kiểm soát kích thước CSS ra sao?
Một giao diện có nhiều breakpoint và media queries bị lặp ở từng file SCSS; bạn sẽ thiết kế mixin responsive dùng Sass map và so kết quả compile với cách viết CSS thủ công như thế nào?
Một nhóm dùng vòng lặp @for để sinh hàng trăm utility classes nhưng tải trang chậm; bạn sẽ xác định những class thực sự cần, đo kích thước CSS và thiết kế lại vòng sinh như thế nào?
Một library dùng Sass nested selectors quá sâu khiến selector cuối khó override; bạn sẽ refactor nesting, dùng & có kiểm soát và kiểm tra specificity của CSS phát hành ra sao?
Một team viết hàm Sass tính độ sáng màu bằng phép toán thủ công nhưng CSS sai khi đầu vào có định dạng màu khác; bạn sẽ chọn Sass color functions và dữ liệu thử nghiệm để kiểm chứng như thế nào?
Một component cần thay padding theo kích thước và trạng thái disabled, nhưng mã SCSS nhân đôi nhiều khai báo; bạn sẽ tổ chức mixin nhận tham số với giá trị mặc định mà không tạo class dư thừa ra sao?
Một project nhập một Sass map token rồi cập nhật một key cho từng theme nhưng CSS không phản ánh thay đổi; bạn sẽ phân biệt cập nhật map ở compile time với CSS custom properties ở runtime như thế nào?
Một thiết kế cần dùng cùng token màu trong Sass cho tính toán và trong JS để đổi chủ đề tức thời; bạn sẽ chọn phần nào làm Sass variable và phần nào là CSS custom property như thế nào?
Một nhóm xây typography scale bằng @each nhưng mỗi heading được tạo nhiều lần do các component đều include mixin; bạn sẽ tổ chức đầu ra chung và cách nhận diện duplicate rules như thế nào?
Một UI kit cần sinh spacing utilities từ một Sass map và bỏ bớt class không dùng; bạn sẽ so chiến lược sinh ở Sass với utilities theo nhu cầu của Tailwind dựa trên CSS output ra sao?
Một developer dùng Sass function để trả lại block declarations thay vì một giá trị, khiến compilation error; bạn sẽ phân biệt vai trò function, mixin và CSS rule trong thiết kế API như thế nào?
Một nhóm cần lồng @media bên trong selector SCSS và muốn dự đoán vị trí rules trong file biên dịch; bạn sẽ đọc output CSS, đối chiếu cascade order và điều chỉnh cấu trúc source ra sao?
Một thư viện SCSS có các phần mở rộng sử dụng @extend và selector bị tổ hợp khó dự đoán; bạn sẽ cân nhắc placeholder selectors với mixin và đánh giá ảnh hưởng đến CSS kích thước thế nào?
Một sản phẩm dùng phép chia số Sass trong biểu thức tính layout và có cảnh báo deprecated division; bạn sẽ tách sass:math.div cho phép toán Sass với CSS calc() khi cần tính ở runtime ra sao?
Một component dùng interpolation để dựng tên CSS custom property và utility class từ token; bạn sẽ kiểm tra tên sinh ra có hợp lệ, không va chạm và không tạo selector vượt phạm vi như thế nào?
Một dự án chuyển từ node-sass sang Dart Sass và gặp khác biệt do @use không được hỗ trợ trong tool cũ; bạn sẽ kiểm kê dependencies, thay compiler và kiểm thử SCSS output ra sao?
Một bản build Sass chạy thành công trên laptop nhưng CI không tìm thấy partial vì đường dẫn import dùng dấu phân cách hệ điều hành; bạn sẽ chuẩn hóa load paths và xác minh build đa môi trường thế nào?
Một trang dashboard báo lỗi CSS chỉ ở production sau minification nhưng source SCSS không dễ dò; bạn sẽ thiết lập source maps qua các bước compile và PostCSS để truy về file gốc ra sao?
Một giao diện có theme SCSS được compile riêng theo từng thương hiệu, nhưng pipeline cache dùng cùng key khiến CSS thương hiệu A xuất hiện ở B; bạn sẽ thiết kế cache key và build artifact QA như thế nào?
Một library cập nhật mixin Sass và kết quả CSS thay đổi ở nhiều trang dù chỉ sửa một module; bạn sẽ tổ chức snapshot output và visual regression tests để phát hiện thay đổi ngoài ý muốn ra sao?
Một team dùng watch mode compile SCSS khi phát triển nhưng release build chạy một lệnh khác, dẫn tới missing CSS; bạn sẽ thống nhất entrypoints và cấu hình dev/CI để bảo đảm cùng kết quả như thế nào?
Một dự án chia partials theo component nhưng cuối cùng nhập mọi file vào một bundle CSS rất lớn; bạn sẽ phân tích dependency graph và lựa chọn entrypoints theo route để giảm tải ra sao?
Một file SCSS có Unicode trong comment và file CSS đầu ra khác bytes giữa hai máy; bạn sẽ cố định compiler, encoding, output style và môi trường để đối chiếu kết quả như thế nào?
Một stylesheet vendor chứa CSS thuần và được nạp qua Sass module system, nhưng một số rules xuất hiện sai thứ tự; bạn sẽ kiểm tra thứ tự import/compile và hệ quả cascade so với output mong muốn ra sao?
Một nhóm áp dụng Sass @use cho file tokens và dự đoán thay biến CSS custom properties trong trình duyệt cũng cập nhật mọi phép toán Sass; bạn sẽ thiết kế thí nghiệm tách compile-time và runtime như thế nào?
Một dự án sinh hai bundle light.scss và dark.scss nhưng phần CSS chung bị nhân đôi trong mỗi bundle; bạn sẽ đánh giá cách dùng CSS variables, tách shared CSS và đo network payload ra sao?
Một ứng dụng nhúng SCSS của package từ node_modules nhưng source maps trỏ ra ngoài workspace và debugger không tìm được source; bạn sẽ cân nhắc cấu hình bundler maps và quy trình kiểm tra như thế nào?
Một sản phẩm cần hỗ trợ trình duyệt mục tiêu bằng prefix cho CSS properties mới; bạn sẽ tích hợp Autoprefixer trong PostCSS, cấu hình Browserslist và kiểm tra CSS trước/sau thế nào?
Một build pipeline chạy Sass rồi PostCSS nhưng plugin nhận file SCSS chưa compile khiến parser lỗi; bạn sẽ bố trí thứ tự transformation và kiểm thử artifact ở từng giai đoạn như thế nào?
Một nhóm dùng PostCSS và tin rằng core tool tự thực hiện mọi tiền tố cùng minification; bạn sẽ thiết kế plugin list và kiểm chứng chính xác trách nhiệm từng plugin ra sao?
Một dự án đặt plugin tối ưu CSS trước plugin mở rộng cú pháp, khiến kết quả selector sai; bạn sẽ xây thử nghiệm đổi thứ tự plugin để xác định pass nào phụ thuộc pass khác thế nào?
Một website dùng CSS nesting theo cú pháp mới nhưng trình duyệt mục tiêu chưa hỗ trợ đầy đủ; bạn sẽ chọn chiến lược transform bằng PostCSS hoặc browser support matrix như thế nào?
Một codebase dùng PostCSS plugin để biến đổi custom properties nhưng cần giữ khả năng đổi theme runtime; bạn sẽ đánh giá liệu phép thay thế compile time có làm mất semantics dự định không ra sao?
Một thư viện đặt Autoprefixer trước bước chuyển cú pháp và thiếu prefix trên declarations mới sinh; bạn sẽ sửa thứ tự plugin và chứng minh tác động bằng diff CSS đầu ra như thế nào?
Một bản release PostCSS làm selector trong CSS bị đổi bởi một plugin bên thứ ba; bạn sẽ xác định plugin nào sửa AST, cố định phiên bản và tạo minimal reproduction ra sao?
Một build dùng plugin PostCSS tạo fallback cho color syntax hiện đại nhưng CSS cuối cùng chứa quá nhiều khai báo; bạn sẽ đối chiếu Browserslist targets và mức fallback thực sự cần như thế nào?
Một ứng dụng dùng custom PostCSS plugin kiểm tra tên màu design tokens, nhưng plugin nhận lỗi khi gặp at-rule từ Tailwind; bạn sẽ phân biệt bước xử lý directive của framework với rule validation như thế nào?
Một CI build nhiều stylesheet cùng lúc và một PostCSS plugin giữ mutable state giữa các lần gọi; bạn sẽ thiết kế test phát hiện cross-file contamination và sửa trạng thái plugin ra sao?
Một package có plugin PostCSS dùng cú pháp mới chưa hỗ trợ trong phiên bản postcss-loader đang cài; bạn sẽ lập ma trận phiên bản plugin, core PostCSS và bundler integration như thế nào?
Một nhóm kiểm thử PostCSS bằng cách chỉ nhìn CSS đã minify, khiến khó định vị bước sinh rule sai; bạn sẽ lưu intermediate outputs và thiết kế pipeline observability ra sao?
Một team muốn dùng PostCSS để chèn RTL transformations cho giao diện hai chiều nhưng layout LTR bị thay đổi; bạn sẽ chọn file variants, thứ tự plugin và chiến lược visual test nào?
Một build runner xuất CSS không ổn định dù source không đổi, bạn sẽ kiểm tra deterministic plugin ordering, plugin versions và nguồn dữ liệu môi trường như thế nào?
Một app bật source maps ở Sass, PostCSS và bundler nhưng browser chỉ dẫn tới CSS minified; bạn sẽ lần theo chain source maps và sửa bước làm mất mapping như thế nào?
Một dự án đã định nghĩa Browserslist cho JavaScript nhưng CSS vẫn thiếu vendor prefixes; bạn sẽ xác định toolchain nào thực sự đọc Browserslist và kiểm tra việc chạy Autoprefixer ra sao?
Một trang dùng grid layout gặp lỗi trên trình duyệt cũ trong khi CSS đã qua Autoprefixer; bạn sẽ rà soát mức hỗ trợ grid prefixing và trường hợp không thể polyfill chỉ bằng prefix như thế nào?
Một nhóm xem CSS compatibility report rồi bật hàng loạt fallback không cần thiết, làm file tăng mạnh; bạn sẽ lựa chọn browser targets dựa trên analytics và đối chiếu tác động lên payload ra sao?
Một product dùng các color functions CSS mới với fallback khác nhau nhưng browser cũ vẫn không đọc được màu; bạn sẽ kiểm tra thứ tự declaration fallback và plugin transform phù hợp như thế nào?
Một ứng dụng dùng @layer của CSS cascade và PostCSS plugin cũ sắp xếp rules làm đổi mức ưu tiên; bạn sẽ thiết kế regression test theo cascade layers để bắt lỗi semantic ra sao?
Một thư viện phát hành CSS trực tiếp cho nhiều consumer có Browserslist targets khác nhau; bạn sẽ quyết định build CSS tương thích rộng hay giao source cho consumer xử lý qua PostCSS dựa trên hợp đồng nào?
Một team chuyển từ file CSS được nhập riêng sang bundler có PostCSS plugins mặc định nhưng không biết khác biệt; bạn sẽ ghi nhận effective plugin configuration và kiểm thử trên CSS property biên nào?
Một plugin thêm vendor prefixes trước minifier nhưng minifier sau đó xóa một vài fallback; bạn sẽ xác định đó là hành vi được cấu hình hay lỗi optimizer qua thử nghiệm trên các browsers mục tiêu như thế nào?
Một giao diện dùng CSS logical properties và gặp layout sai khi chuyển ngôn ngữ RTL; bạn sẽ phân biệt hỗ trợ của trình duyệt, post-processing và lỗi thiết kế CSS gốc như thế nào?
Một component dùng custom media queries nhưng production CSS còn nguyên at-rule chưa được target browser hỗ trợ; bạn sẽ kiểm tra plugin xử lý custom media đã chạy và thứ tự import definitions ra sao?
Một CI muốn báo lỗi nếu CSS output chứa cú pháp không hỗ trợ trên danh sách trình duyệt đã cam kết; bạn sẽ kết hợp compatibility audit và kiểm thử trình duyệt thực để tránh niềm tin quá mức vào transforms như thế nào?
Một ứng dụng hỗ trợ cả dark mode và high contrast mode, nhưng PostCSS biến mất media queries do cấu hình tối ưu sai; bạn sẽ dùng fixture CSS và visual assertions để chứng minh vấn đề ra sao?
Hai component React đều khai báo .button trong hai file CSS khác nhau và đang đè style lẫn nhau; bạn sẽ tích hợp CSS Modules, giải thích tên lớp local được tạo và kiểm thử tính cô lập ra sao?
Một dự án dùng CSS Modules nhưng component lại truy cập class bằng chuỗi literal không có trong export map; bạn sẽ xây type declarations hoặc lint rule để phát hiện trước runtime như thế nào?
Một thư viện UI có utility class toàn cục và class CSS Modules cục bộ cùng áp lên button; bạn sẽ dùng :global có chủ đích và kiểm tra cascade specificity để tránh leakage ra sao?
Một component cần tái sử dụng quy tắc layout từ một class trong file CSS Modules khác; bạn sẽ dùng composition hoặc biến CSS và so ảnh hưởng tới output cùng class export thế nào?
Một team dùng CSS Modules nhưng tên class được hash khác giữa server render và client hydration; bạn sẽ đối chiếu module naming config, build inputs và SSR setup để tìm nguyên nhân ra sao?
Một codebase hiện có BEM global selectors và muốn chuyển dần sang CSS Modules; bạn sẽ lập chiến lược migration giữ style cũ, tránh xung đột và kiểm thử theo component như thế nào?
Một thư viện export CSS Modules cho dự án tiêu thụ có bundler khác, dẫn đến import styles trả undefined; bạn sẽ xác định hợp đồng build và liệu nên phát JS+CSS đã xử lý hay source như thế nào?
Một component dùng CSS Modules với selector :global cho body và vô tình làm đổi typography toàn trang; bạn sẽ thiết kế nguyên tắc giới hạn global selectors và test phạm vi tác động ra sao?
Một lớp CSS Modules được ghép bằng chuỗi tên BEM khi runtime, nhưng class hashed không tương ứng; bạn sẽ thiết kế mapping theo keys hoặc helper để xử lý modifiers một cách an toàn như thế nào?
Một nhóm muốn liên kết class export của CSS Modules với TypeScript, nhưng file d.ts sinh ra không được cập nhật sau đổi tên; bạn sẽ tự động hóa type generation và CI validation ra sao?
Một ứng dụng muốn override style từ component con có CSS Modules mà không dùng selector xuyên qua hash, bạn sẽ đánh giá component props, CSS variables và utility class hooks như thế nào?
Một CSS Modules file chứa animation keyframes trùng tên với component khác; bạn sẽ kiểm tra cách bundler xử lý local identifiers và viết test cho animation name collision ra sao?
Một app dùng CSS Modules cùng Sass variables nhưng muốn đổi brand color lúc runtime; bạn sẽ phân biệt SCSS compile-time variables với CSS custom properties trong class cục bộ như thế nào?
Một component kết hợp CSS Modules với Tailwind utilities, nhưng class from module có specificity cao hơn và thắng variant hover; bạn sẽ phân tích order/specificity và tái tổ chức rule ra sao?
Một monorepo có hai phiên bản css-loader hoặc plugin CSS Modules nên tên export camelCase khác nhau; bạn sẽ xác định cấu hình tương thích và kiểm thử import statements từ phía consumer như thế nào?
Một package có lớp .card trong CSS Modules nhưng snapshot test chỉ thấy class name hashed, không phát hiện style bị sai; bạn sẽ kết hợp assertions theo vai trò component và visual regression thế nào?
Một trang sản phẩm có nhiều class utilities Tailwind viết trực tiếp trong template, nhưng CSS cuối thiếu class ở widget tải động; bạn sẽ kiểm tra cơ chế quét source và cách biểu diễn danh sách class để tool nhận diện ra sao?
Một team tạo tên class Tailwind bằng cách nối "bg-" với màu lấy từ API, rồi production build không phát sinh các class đó; bạn sẽ thiết kế mapping tĩnh hoặc safelist tương thích với phiên bản đang dùng như thế nào?
Một dashboard phải responsive theo ba breakpoint và code chứa nhiều overrides chồng chéo; bạn sẽ chọn utilities responsive, đo CSS output và thử các chiều rộng màn hình thế nào?
Một component Tailwind hiển thị đúng dark mode trong dev nhưng không đổi khi người dùng bật theme thủ công; bạn sẽ đối chiếu chiến lược dark variant và selector/theme state với phiên bản framework như thế nào?
Một UI kit dùng Tailwind để chuẩn hóa spacing nhưng một số trang tự viết pixel values tùy tiện; bạn sẽ xây design tokens và giới hạn arbitrary values theo chính sách thiết kế như thế nào?
Một ứng dụng tạo theme cho nhiều khách hàng bằng Tailwind utilities, nhưng bundle nhân đôi toàn bộ màu theo khách hàng; bạn sẽ xem xét CSS custom properties và theme token reuse để giảm CSS như thế nào?
Một team cần style theo hover, focus-visible và disabled cho nút bấm, nhưng giao diện dùng chuột đúng còn bàn phím sai; bạn sẽ thiết kế variants và kiểm thử accessibility của từng trạng thái ra sao?
Một developer áp utilities Tailwind vào HTML do CMS sinh ra mà các class không nằm trong source files của app; bạn sẽ xây cơ chế khai báo nguồn cần scan và kiểm chứng CSS release như thế nào?
Một dự án muốn dùng @apply trong custom CSS để tái sử dụng utilities nhưng gặp lỗi không nhận class từ stylesheet riêng; bạn sẽ kiểm tra phạm vi theme/reference và lộ trình build theo phiên bản nào?
Một thư viện component truyền className từ caller, rồi utilities của caller không override được styles mặc định; bạn sẽ đánh giá conflict resolution, merge policy và tài liệu API như thế nào?
Một team chuyển từ Sass utilities thủ công sang Tailwind và thấy kích thước CSS tăng, bạn sẽ đối chiếu số classes thực dùng, cách scan và bundled CSS trước/sau ra sao?
Một biểu mẫu yêu cầu các trạng thái validation success/error mà team đang lặp hàng chục class strings trong component; bạn sẽ thiết kế component variants hoặc mapping cấu hình dễ kiểm thử như thế nào?
Một ứng dụng chọn utility classes theo trạng thái được tải từ database, nhưng dữ liệu ngoài nằm ngoài quy ước lớp thiết kế; bạn sẽ tách mapping hợp lệ với validation runtime và kiểm tra tránh class injection ra sao?
Một dự án tạo bảng có hàng trăm cột và dùng arbitrary values cho width mỗi cột; bạn sẽ quyết định khi nào giữ utility Tailwind, khi nào dùng style properties runtime và đánh giá CSS output thế nào?
Một trang sử dụng Tailwind utilities cùng CSS reset của thư viện khác làm thay đổi margin mặc định; bạn sẽ phân tích Preflight, thứ tự stylesheets và cách giới hạn tác động toàn trang ra sao?
Một team dùng responsive variants nhưng hình ảnh ở mobile bị tràn container do utility cũ còn tồn tại; bạn sẽ kiểm tra kết quả CSS theo breakpoint và thứ tự áp dụng lớp như thế nào?
Một app bật chế độ contrast cao nhưng chỉ có theme dark/light của Tailwind, bạn sẽ bổ sung trạng thái accessibility và kiểm thử với OS preference thay vì giả định dark mode là đủ thế nào?
Một dự án Tailwind v3 dùng tailwind.config.js với theme colors mở rộng nhưng đã chuyển sang v4; bạn sẽ lên kế hoạch chuyển token phù hợp sang @theme trong CSS và kiểm chứng các utilities được sinh ra thế nào?
Một workspace Tailwind v4 không tạo class từ package giao diện nội bộ trong node_modules, bạn sẽ dùng khai báo @source phù hợp rồi so CSS output trước/sau như thế nào?
Một ứng dụng Tailwind v4 khai báo @theme cho màu thương hiệu nhưng JS code vẫn cập nhật CSS variables riêng có tên khác; bạn sẽ thiết kế quy ước token thống nhất giữa utilities và runtime theme ra sao?
Một team muốn thay đổi toàn bộ namespace màu trong Tailwind v4, nhưng sau @theme các class mặc định biến mất; bạn sẽ đọc quy tắc reset namespace và kiểm thử danh sách class cần giữ như thế nào?
Một project Tailwind v4 dùng CSS-first configuration nhưng build vẫn phụ thuộc một PostCSS plugin cũ dành cho v3; bạn sẽ phân biệt integration package cần dùng và kiểm tra pipeline hiện hành ra sao?
Một component library có theme.css được chia sẻ giữa nhiều ứng dụng dùng Tailwind v4; bạn sẽ tổ chức @theme tokens và nhập theme để tránh bundle trùng lặp hoặc sai thứ tự cascade ra sao?
Một design system muốn tạo utility tùy biến có hỗ trợ hover và responsive variants trong Tailwind v4; bạn sẽ cân nhắc @utility thay vì selector CSS thông thường và viết thử nghiệm class như thế nào?
Một app đặt @custom-variant cho theme midnight nhưng style chỉ đổi ở một phần DOM; bạn sẽ kiểm tra variant selector, phạm vi data-theme và CSS specificity như thế nào?
Một đội muốn override CSS mặc định của Tailwind bằng stylesheet độc lập nhưng @layer ordering khiến rule riêng không có hiệu lực; bạn sẽ kiểm tra thứ tự layers và cách định nghĩa utility overrides ra sao?
Một product dùng Tailwind v3 và v4 đồng thời trong microfrontends, một trang có class names trùng nhưng semantics khác; bạn sẽ định nghĩa ranh giới bundle và chính sách migration từng ứng dụng như thế nào?
Một nhóm muốn tree-shake utilities không dùng trong Tailwind v4 nhưng dữ liệu class nằm trong files bị bỏ khỏi auto-detection; bạn sẽ so kết quả quét, @source và network payload ra sao?
Một trang theme v4 dùng token OKLCH nhưng design QA chỉ so mã màu hex thủ công; bạn sẽ xây phép kiểm tra màu hiển thị trên browser hỗ trợ, contrast và tính nhất quán token như thế nào?
Một nhóm nâng từ Tailwind v3 lên v4 và gặp thay đổi defaults ảnh hưởng button spacing; bạn sẽ lập ma trận component snapshots cùng CSS output và kiểm soát những lớp bị thay đổi như thế nào?
Một trang quản trị dùng Bootstrap 5.3 và muốn đổi màu primary mà không sửa source vendor; bạn sẽ thiết kế entry SCSS custom với biến !default và kiểm tra CSS compile ra sao?
Một công ty thêm màu thương hiệu vào $theme-colors của Bootstrap 5.3 nhưng các utility variants mới không sinh đúng; bạn sẽ kiểm tra Sass map keys và thứ tự nhập modules như thế nào?
Một nhóm muốn xóa các màu mặc định khỏi Bootstrap Sass map để giảm CSS nhưng compilation fail do mất key bắt buộc; bạn sẽ xác định phụ thuộc nội bộ và lựa chọn override an toàn ra sao?
Một application hỗ trợ dark mode bằng Bootstrap 5.3 nhưng chỉ đổi data-bs-theme ở một container, còn modal gắn vào body vẫn sáng; bạn sẽ kiểm tra vị trí DOM và phạm vi CSS variables như thế nào?
Một website dùng Bootstrap 5.3 với dark/light themes nhưng muốn cho người dùng chuyển chế độ thay vì chỉ dựa OS; bạn sẽ thiết kế logic data-bs-theme và lưu lựa chọn cùng kiểm thử tương tác ra sao?
Một thành phần Bootstrap cần màu nền động theo tenant, nhưng màu được gắn cứng trong Sass ở build; bạn sẽ cân nhắc CSS variables trong runtime và chi phí compile nhiều theme như thế nào?
Một team custom spacing utilities Bootstrap từ Sass utilities API nhưng classes mới không xuất hiện trong bundle; bạn sẽ kiểm tra thứ tự cấu hình map, import utilities API và lệnh compile ra sao?
Một layout dùng Bootstrap grid nhưng một developer tự đặt width cho columns bằng selector mạnh hơn, khiến breakpoint bị phá; bạn sẽ đối chiếu CSS grid utilities và thứ tự cascade để sửa như thế nào?
Một ứng dụng cần tùy chỉnh component Button theo design tokens trong Bootstrap mà không lạm dụng !important; bạn sẽ so các lựa chọn Sass variables, component CSS variables và class riêng ra sao?
Một sản phẩm kết hợp Bootstrap JS components với CSS build chỉ nhập grid và utilities; modal không hiển thị như mong đợi, bạn sẽ xác định CSS component thiếu và ranh giới JS behavior như thế nào?
Một monorepo dùng Bootstrap CSS precompiled và bản Sass tự biên dịch trong cùng trang, gây duplicate rules; bạn sẽ thiết kế kiểm kê import paths và chiến lược chỉ giữ một nguồn styles như thế nào?
Một website triển khai dark mode bằng CSS của Bootstrap nhưng icon SVG riêng không đổi màu; bạn sẽ xác định vai trò currentColor, CSS vars và assets không kế thừa theme như thế nào?
Một thư viện Bootstrap Sass được custom ở nhiều ứng dụng nhưng biến $primary sửa sau khi import thì CSS không đổi; bạn sẽ kiểm tra thời điểm override so với !default và compile order như thế nào?
Một giao diện hiển thị lỗi accessibility khi dùng palette Bootstrap mặc định trên một nền tùy biến; bạn sẽ cân nhắc biến đổi màu trong Sass, CSS vars và phép kiểm tra contrast thực tế ra sao?
Một dự án muốn giảm kích thước Bootstrap bundle chỉ dùng form, grid và buttons; bạn sẽ cấu hình chọn partials và đánh giá dependencies giữa utilities/components để tránh thiếu CSS thế nào?
Một sản phẩm vừa dùng utility Bootstrap vừa dùng Tailwind và class tên giống nhau tạo style xung đột; bạn sẽ phân tích nguồn CSS, cascade layers và quy ước namespace để tránh collision ra sao?
Một nhóm muốn xuất hai giao diện thương hiệu từ cùng source Bootstrap SCSS nhưng cache CDN làm khách hàng nhận nhầm theme; bạn sẽ thiết kế tên artifact, hash và đường tải stylesheet như thế nào?
Một nhóm CSS nhận nhiều PR với lỗi tên property và selector không hợp lệ nhưng phát hiện muộn trên browser; bạn sẽ đưa Stylelint vào CI và thiết kế cấu hình recommended cùng file include/exclude như thế nào?
Một codebase SCSS dùng @mixin, @include và @use bị Stylelint báo unknown at-rule khi áp CSS rules mặc định; bạn sẽ chọn parser/config cho SCSS và phân biệt rules hợp lệ ra sao?
Một dự án Tailwind CSS v4 có @theme và @utility nhưng Stylelint báo lỗi trong khi build thành công; bạn sẽ xác định parser, plugin compatibility và chính sách rule exceptions có phạm vi như thế nào?
Một stylesheet dùng PostCSS custom at-rules chưa được parser chuẩn hiểu, nhưng team muốn giữ kiểm tra lỗi chính tả CSS; bạn sẽ điều chỉnh Stylelint mà không tắt toàn bộ rule unknown-at-rules ra sao?
Một đội bật autofix trên Stylelint cho SCSS và thấy thứ tự declarations thay đổi làm cascade khác; bạn sẽ thiết kế bước kiểm tra diff, visual tests và phân loại rule an toàn tự sửa như thế nào?
Một monorepo có ba packages dùng CSS, SCSS và CSS Modules với parser khác nhau; bạn sẽ tổ chức cấu hình Stylelint base và overrides theo file extension như thế nào?
Một team yêu cầu Stylelint bắt lỗi các màu cứng không qua design tokens, nhưng có trường hợp fallback browser bắt buộc; bạn sẽ thiết kế custom rule hoặc policy exception có kiểm thử ra sao?
Một CSS file có @media rules lặp lại gây mâu thuẫn nhưng Stylelint chỉ báo một vài issues; bạn sẽ phân biệt static lint với computed style runtime và bổ sung test nào?
Một nhóm thêm plugin kiểm tra thứ tự property và gặp lỗi xung đột với format của Prettier; bạn sẽ quyết định tool sở hữu formatting và tool sở hữu semantic lint như thế nào?
Một pipeline lint toàn bộ CSS generated trong dist làm xuất hiện hàng nghìn lỗi vendor prefix không phải source của team; bạn sẽ phân biệt source CSS cần lint với output artifact cần audit ra sao?
Một ứng dụng dùng :global và :local của CSS Modules, Stylelint báo selector không chuẩn; bạn sẽ chọn cú pháp hỗ trợ và kiểm tra scope ngoại lệ để vẫn phát hiện lỗi selector thực như thế nào?
Một bộ quy tắc Stylelint áp đặt độ sâu nesting tối đa làm fail legacy SCSS, bạn sẽ triển khai theo baseline và lộ trình giảm nesting mà không chặn mọi release ra sao?
Một CI chạy lint thành công trên macOS nhưng fail Windows vì glob matching đường dẫn khác; bạn sẽ chuẩn hóa lệnh Stylelint, file glob và cách chạy trong repo ra sao?
Một team tắt severity của rule thiếu semicolon do dùng Sass/SCSS style mới, rồi các file CSS thuần xuất syntax error; bạn sẽ chọn syntax-aware config và quy trình compiler QA như thế nào?
Một dự án có nhiều chú thích stylelint-disable được thêm theo thời gian, bạn sẽ xây audit kiểm tra lý do, phạm vi và các exception đã không còn cần để tránh che lỗi ra sao?
Một developer sửa lỗi bằng stylelint --fix nhưng generated CSS khác bản production, bạn sẽ xác định chỗ nào được fix, chỗ nào bị PostCSS biến đổi và cách lưu diff ở từng bước như thế nào?
Một dự án Vite nhập SCSS, CSS Modules và Tailwind trong cùng component nhưng build production thiếu style, bạn sẽ xác định thứ tự transform của Sass, PostCSS và bundle CSS cùng các file config nào?
Một ứng dụng Webpack có sass-loader, postcss-loader và css-loader nhưng đặt thứ tự khai báo sai, dẫn tới CSS Modules exports rỗng; bạn sẽ mô tả chiều thực thi loaders và xây test isolate như thế nào?
Một hệ thống SSR render HTML dùng CSS Modules class hash từ server khác client, gây hydration warning; bạn sẽ cố định build naming options và kiểm tra rendered markup cùng CSS asset như thế nào?
Một codebase dùng PostCSS ở hai nơi, cả trong bundler và một script riêng, khiến Autoprefixer chạy lặp; bạn sẽ kiểm kê effective plugins và đo duplicate output trong CSS bundle ra sao?
Một ứng dụng chia CSS theo route nhưng bundler xuất một file duy nhất cho toàn bộ trang, làm time-to-first-style chậm; bạn sẽ so chiến lược code splitting CSS và preloading theo UX như thế nào?
Một library xuất component JS và file CSS riêng nhưng consumers thường quên import CSS, gây UI không có style; bạn sẽ thiết kế packaging contract và kiểm thử trên consumer app như thế nào?
Một bundler dùng CSS Modules d.ts generator trong watch mode nhưng CI tạo declarations sau khi typecheck, khiến imports lỗi; bạn sẽ tổ chức pipeline generation, typecheck và style build theo thứ tự nào?
Một trang React dùng dynamic import component kéo theo CSS chunk, nhưng khi chuyển route nhanh có flash of unstyled content; bạn sẽ kiểm tra CSS loading order và chiến lược preload hoặc critical CSS ra sao?
Một monorepo có package Tailwind riêng và app chính, nhưng source scanner không đi qua package; bạn sẽ liên kết output artifacts và cấu hình nguồn scan theo phiên bản framework như thế nào?
Một team chạy CSS minifier hai lần ở PostCSS và bundler khiến source maps bị mất; bạn sẽ thiết kế một đầu mối tối ưu cuối cùng và kiểm tra mapping cùng fidelity ra sao?
Một workspace chứa Bootstrap Sass và SCSS riêng, nhưng bundler cache không invalidate khi thay file tokens; bạn sẽ xác định dependency graph và chiến lược cache invalidation như thế nào?
Một app có build dev CSS đúng nhưng production CSS missing classes vì tree-shaking hoặc source detection, bạn sẽ xây kịch bản so hai pipeline với cùng component fixtures ra sao?
Một project xây component package với CSS Modules scoped nhưng consumers dùng bundler không xử lý CSS trong node_modules, bạn sẽ đánh giá phương án phát CSS đã compile và public class API ra sao?
Một dev tool cài nhiều phiên bản PostCSS và stylelint plugins trong workspace, làm kết quả pipeline khác nhau giữa packages; bạn sẽ kiểm tra dependency graph, lockfile và executable resolution như thế nào?
Một dự án đặt file CSS generated vào source control, nhưng CI luôn tái tạo bytes khác nhau; bạn sẽ xác định yếu tố version, sort order, line endings và minifier options như thế nào?
Một ứng dụng dùng source map để debug SCSS nhưng bundler inline CSS vào JS thay vì tạo file CSS, bạn sẽ điều chỉnh cách trích CSS và xác minh developer tooling không mất trace ra sao?
Một trang ecommerce tải CSS bundle rất lớn nhưng phần lớn rules không dùng ở landing page; bạn sẽ đo coverage, so routes và chọn tách critical CSS hoặc loại bỏ selectors thừa theo tiêu chí nào?
Một nhóm áp dụng purge CSS tổng quát cho ứng dụng Tailwind và CSS Modules rồi mất style ở modal tải động; bạn sẽ kiểm tra class detection, safelist và build fixtures để sửa ra sao?
Một sản phẩm cần hỗ trợ trình duyệt cũ lẫn mới, nhưng Autoprefixer và fallback plugins tăng CSS output mạnh; bạn sẽ chọn browsers targets và chiến lược progressive enhancement như thế nào?
Một design system định phân phối CSS đã minify, nhưng consumer còn cần source map để debug; bạn sẽ xác định artifact nào cần publish và kiểm tra source map không làm lộ dữ liệu nhạy cảm như thế nào?
Một trang có font và theme styles tải muộn, gây layout shift; bạn sẽ thiết kế tải CSS và fonts, đồng thời theo dõi CLS/LCP để chứng minh cải thiện như thế nào?
Một team giảm kích thước CSS bằng cách gộp selectors nhưng làm đổi specificity của component; bạn sẽ kiểm tra ảnh hưởng của minifier bằng visual regression ở các trạng thái hover/focus như thế nào?
Một trang mobile dùng utilities của hai frameworks và CSS precompiled chung, gây duplicate classes; bạn sẽ kiểm kê bundle modules và đo byte savings khi loại một framework ra sao?
Một ứng dụng bắt buộc light/dark themes nhưng đóng gói hai bản CSS đầy đủ, gây lặp tài nguyên; bạn sẽ đánh giá runtime CSS variables với build-time theme variants và memory/paint cost ra sao?
Một bundle CSS chứa hàng nghìn selectors từ Sass @each loops, nhưng app thực tế dùng rất ít; bạn sẽ đo class usage và quyết định thay bằng utility generation theo nhu cầu như thế nào?
Một team tạo nhiều @media queries trùng breakpoint, CSS bloat và khó debug; bạn sẽ cân nhắc hậu xử lý gộp media queries nhưng giữ đúng cascade order bằng test nào?
Một trang dùng grid utilities của Bootstrap cùng Tailwind spacing utilities, nhưng nhiều breakpoint tạo xung đột khó thấy; bạn sẽ lập ma trận viewport và lấy computed styles để xác định nguồn thắng ra sao?
Một sản phẩm có theme runtime bằng CSS variables nhưng thiết kế màu foreground/background tương phản kém; bạn sẽ bổ sung audit WCAG cùng visual tests ở nhiều theme như thế nào?
Một release cắt bỏ source maps để giảm payload nhưng vẫn muốn debug production errors; bạn sẽ đề xuất lưu maps không public và thiết kế ánh xạ build hashes về source ra sao?
Một trang hỗ trợ right-to-left và dùng CSS Modules, Tailwind, Bootstrap cùng lúc; bạn sẽ tổ chức CSS logical properties, variants và kiểm thử hai hướng chữ trên browser như thế nào?
Một ứng dụng tối ưu CSS bằng tính năng build mới và thấy network transfer nhỏ hơn nhưng render chậm hơn; bạn sẽ thiết kế benchmark tách parse, style recalculation, layout và cache effects ra sao?
Một module CSS chỉ dùng cho màn hình in nhưng được tải trên mọi route; bạn sẽ cân nhắc media attribute và CSS code splitting để giảm payload mà không làm hỏng print stylesheet như thế nào?
Một nhóm xây trang quản trị mới với Bootstrap grid, Tailwind utilities và SCSS cho components nhưng mỗi lớp style dùng naming khác nhau; bạn sẽ thiết kế chiến lược tổ chức CSS và ownership để tránh cascade xung đột như thế nào?
Một công ty di chuyển từ Bootstrap Sass overrides sang Tailwind theme tokens, nhưng một số component cũ còn phụ thuộc $theme-colors; bạn sẽ lập kế hoạch chuyển tiếp và test thay đổi màu theo từng màn hình ra sao?
Một component library có CSS Modules cho scope, Sass cho tokens và PostCSS cho compatibility, rồi build artifact thiếu classes ở phiên bản production; bạn sẽ dựng pipeline kiểm chứng từng bước và thứ tự transforms như thế nào?
Một ứng dụng đặt theme tokens trong Sass nhưng plugin PostCSS còn biến đổi CSS custom properties, gây đổi màu bất ngờ; bạn sẽ làm rõ nguồn chân lý và trách nhiệm từng lớp compile/runtime ra sao?
Một hệ thống thiết kế phục vụ khách hàng đa thương hiệu muốn cho phép đổi theme mà không rebuild toàn site; bạn sẽ kết hợp CSS variables, Tailwind theme utilities và Bootstrap color mode theo phạm vi nào?
Một nhóm muốn lint SCSS và CSS Modules nhưng giữ directives Tailwind hợp lệ, rồi đưa rule autofix vào precommit; bạn sẽ tổ chức test fixture và policy exceptions để không làm hỏng build ra sao?
Một team phát hành thư viện UI có CSS đã build và cả SCSS sources cho khách hàng tùy chỉnh; bạn sẽ thiết kế export contracts, version compatibility và thử cài từ phía consumer như thế nào?
Một microfrontend dùng Tailwind v4 còn shell dùng Bootstrap 5.3 và cả hai cùng inject reset styles; bạn sẽ lựa chọn cách tách phạm vi CSS, thứ tự load và xác minh computed style ra sao?
Một dự án nâng Dart Sass, PostCSS, Tailwind và Stylelint trong cùng sprint rồi gặp regression trên một thành phần; bạn sẽ thiết kế ma trận nâng từng công cụ và test artifact để truy nguồn thay đổi thế nào?
Một ứng dụng triển khai nhiều entry CSS cho locale LTR và RTL nhưng CDN cache trả sai file, bạn sẽ xác định naming, cache keys, hash và smoke tests cho locale routes như thế nào?
Một nhóm dự kiến chuyển từ cấu hình Tailwind cũ sang CSS-first v4 trong khi custom stylesheet vẫn là SCSS; bạn sẽ xác định thứ tự compile SCSS/Tailwind/PostCSS và cách giữ tokens dùng chung như thế nào?
Một sản phẩm dùng CSS Modules cho styles scoped nhưng truyền className public cho consumer muốn custom; bạn sẽ định nghĩa hợp đồng override, độ ưu tiên và kiểm thử consumer app ra sao?
Một trang checkout dùng Bootstrap modal, Tailwind focus utilities và custom Sass animation, nhưng keyboard focus bị ẩn; bạn sẽ dùng accessibility test và computed styles để xác định rule gây lỗi thế nào?
Một repository chỉ kiểm thử mã JavaScript nhưng bỏ qua CSS compilation trong CI, dẫn đến lỗi khi một Sass partial bị xóa; bạn sẽ thiết kế quality gate kết hợp Stylelint, build CSS, browser smoke và snapshot nào?
Một nhóm muốn chứng minh tối ưu hóa CSS không đổi diện mạo, nhưng chỉ so kích thước file đầu ra; bạn sẽ bổ sung visual regression, browser matrix và kiểm tra theme responsive như thế nào?
Một dịch vụ SaaS phân phối nhiều theme và dùng SCSS, Tailwind, Bootstrap cùng lúc; bạn sẽ đề xuất bộ tiêu chí quyết định phần nào giữ, phần nào loại để giảm phụ thuộc và rủi ro lâu dài như thế nào?
