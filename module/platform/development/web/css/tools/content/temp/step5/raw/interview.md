Khi một dự án đang dùng Sass @import ở hàng trăm file SCSS cần chuyển sang module system, bạn sẽ lập kế hoạch dùng @use và @forward thế nào để tránh trùng CSS và vỡ namespace?
Nếu hai module Sass cùng khai báo biến tên primary, bạn sẽ giải thích cách namespace của @use ngăn xung đột và khi nào việc dùng as * có thể gây rủi ro như thế nào?
Khi thiết kế một thư viện token SCSS cho nhiều ứng dụng, bạn sẽ dùng @forward để kiểm soát public API và che các biến nội bộ mà không bắt người dùng biết cấu trúc thư mục ra sao?
Với một module Sass có biến cấu hình dùng !default, bạn sẽ tổ chức @use ... with để nhiều ứng dụng cung cấp giá trị chủ đề khác nhau và xác minh thứ tự tải như thế nào?
Nếu hai component @use cùng một module tạo ra CSS side effect, bạn sẽ phân tích quy tắc tải module một lần của Sass và điều kiện có thể vẫn khiến CSS bị lặp như thế nào?
Khi muốn chuyển những màu và kích thước lặp lại trong SCSS thành design tokens, bạn sẽ chọn Sass variables hay CSS custom properties theo nhu cầu thay đổi tại runtime ra sao?
Với một giao diện hỗ trợ đổi theme mà không tải lại trang, bạn sẽ phân biệt giá trị Sass được tính khi biên dịch với custom properties được cập nhật trong trình duyệt như thế nào?
Nếu cần tổ chức token cho màu, typography và spacing theo nhiều nhãn hàng, bạn sẽ chọn cấu trúc Sass map và hàm truy xuất có fallback như thế nào để giảm sai khóa?
Khi một Sass map chứa cấu hình nested cho breakpoint, bạn sẽ kiểm tra việc cập nhật map có thay thế mất nhánh khác và viết phép thử đầu ra CSS ra sao?
Với một mixin tạo media query responsive, bạn sẽ thiết kế tham số nhận breakpoint và thông báo lỗi khi người dùng truyền key không tồn tại như thế nào?
Nếu một mixin Sass có nhiều tham số tùy chọn dẫn tới lời gọi khó đọc, bạn sẽ cân nhắc keyword arguments và mặc định để giảm xung đột giữa các component ra sao?
Khi cân nhắc sử dụng mixin thay vì placeholder selector và @extend, bạn sẽ phân tích khác biệt về CSS đầu ra, selector được gộp và chi phí bảo trì như thế nào?
Với một helper SCSS chỉ tính toán spacing và không tạo CSS rule, bạn sẽ chọn @function hay @mixin và thiết kế kiểm thử đầu vào không hợp lệ như thế nào?
Nếu một hàm Sass cần chia đơn vị chiều dài để tính tỷ lệ, bạn sẽ xử lý thay đổi về phép chia slash và chuyển sang math.div như thế nào?
Khi một bộ biến SCSS dùng phép toán với rem, px và số thuần, bạn sẽ phát hiện phép cộng hoặc nhân sai đơn vị và giới hạn dữ liệu chấp nhận ra sao?
Với SCSS nested selectors nhiều cấp khiến CSS cuối cùng quá cụ thể, bạn sẽ đưa ra nguyên tắc giới hạn nesting depth và kiểm tra độ ưu tiên selector như thế nào?
Nếu dùng parent selector & trong một component với modifier và pseudo-class, bạn sẽ dự đoán selector đầu ra và phát hiện trường hợp ghép tên class sai như thế nào?
Khi một mixin chèn nội dung qua @content, bạn sẽ thiết kế phạm vi biến được tham chiếu và kiểm tra trường hợp callback style block không cung cấp nội dung ra sao?
Nếu hai team tự tạo mixin responsive khác nhau cho cùng breakpoint, bạn sẽ tổ chức API Sass chung và phép kiểm tra CSS generated để tránh media query chồng chéo như thế nào?
Khi một dự án Sass dùng @each để sinh nhiều utility class, bạn sẽ xác định điểm dừng cho số biến thể để tránh tạo hàng nghìn selector không được dùng ra sao?
Với vòng lặp @for sinh hệ thống grid, bạn sẽ phân biệt giới hạn through và to cùng tác động lên số class được tạo như thế nào?
Nếu cấu hình theme yêu cầu nhiều màu biến thể cho trạng thái hover và disabled, bạn sẽ dùng color functions của Sass có kiểm soát thay vì dựa vào pha màu thủ công như thế nào?
Khi chuyển code Sass cũ dùng hàm màu global sang API module sass:color, bạn sẽ kiểm tra các khác biệt tính toán và thay đổi màu cuối cùng trên giao diện ra sao?
Với một module SCSS có file partial chỉ cung cấp biến và mixin, bạn sẽ bố trí file entry ra sao để không biên dịch partial thành CSS riêng trong output?
Nếu một dự án có nhiều file SCSS được bundler coi là entry, bạn sẽ kiểm tra việc mỗi entry import cả bộ style nền khiến reset và global styles xuất hiện lặp lại như thế nào?
Khi cần chia style thành base, components và utilities, bạn sẽ phối hợp cấu trúc Sass với cascade layers hoặc thứ tự import CSS để hạn chế phụ thuộc vị trí file ra sao?
Với component có style dùng CSS nesting chuẩn và file khác dùng Sass nesting, bạn sẽ xác định cú pháp nào thuộc bước tiền xử lý và tương thích trình duyệt ra sao?
Nếu selector nested trong Sass bị thay đổi kết quả sau nâng phiên bản compiler, bạn sẽ lập bộ regression test so CSS emitted thay vì chỉ kiểm tra SCSS parse hợp lệ như thế nào?
Khi thư viện Sass được cung cấp qua npm package, bạn sẽ cấu hình đường dẫn tải module và public entry để consumer @use mà không phụ thuộc thư mục source nội bộ ra sao?
Với một thư viện component phải cho phép app ghi đè token, bạn sẽ thiết kế default values và ranh giới cấu hình để consumer không phải sửa file trong node_modules như thế nào?
Nếu một token Sass chuyển từ number sang CSS var, bạn sẽ tìm những phép tính và hàm màu compile-time không còn áp dụng được và thiết kế phương án thay thế ra sao?
Khi lỗi Sass xuất phát từ mixin được gọi qua nhiều module, bạn sẽ đọc stack trace compiler và source map để tìm nơi định nghĩa và nơi truyền tham số sai như thế nào?
Với việc biên dịch Sass trên CI và máy cục bộ cho kết quả khác nhau, bạn sẽ kiểm tra compiler implementation, phiên bản dependency và options nào trước tiên?
Nếu đội chuyển từ một implementation Sass cũ sang Dart Sass, bạn sẽ xác định các API và cú pháp bị deprecated để sửa có kiểm chứng mà không đổi theme ra sao?
Khi CSS đầu ra của một thư viện SCSS tăng mạnh theo mỗi lần thêm component, bạn sẽ đo tác động của mixin expansion và @extend rồi chọn cách tái sử dụng nào như thế nào?
Với một theme SCSS có map tokens có thể bị người dùng mở rộng, bạn sẽ quy định merge nông hay merge sâu và xây test cho khóa thiếu, khóa thừa như thế nào?
Nếu một ứng dụng cần tạo hai bundle CSS cho theme sáng và tối bằng Sass, bạn sẽ quyết định cách tách entry point và kiểm tra những style dùng chung không bị phát lại ra sao?
Khi một component dùng SCSS scoped theo quy ước BEM, bạn sẽ tổ chức nesting để selector modifier không phụ thuộc DOM hierarchy quá sâu và khó tái sử dụng như thế nào?
Với một file SCSS được biên dịch sau khi nâng cấp dependency, một số hàm tự đặt trùng tên với Sass built-ins, bạn sẽ xác định xung đột và thiết kế namespace ra sao?
Nếu dùng interpolations trong selector hoặc tên CSS property từ dữ liệu Sass map, bạn sẽ kiểm tra token nào có thể tạo CSS không hợp lệ và cảnh báo sớm như thế nào?
Khi một mixin tự thêm vendor prefix trong SCSS nhưng pipeline cũng chạy Autoprefixer, bạn sẽ phân định trách nhiệm của compiler và PostCSS để tránh declaration trùng như thế nào?
Với một component có CSS custom properties được gán trong :root và gán lại trong media query, bạn sẽ xác định phần Sass nào phải biên dịch và phần nào cần giữ runtime ra sao?
Nếu muốn chia sẻ Sass variables cho mã TypeScript trong một design system, bạn sẽ chọn hướng sinh token chuẩn từ nguồn duy nhất thay vì parse lại CSS output như thế nào?
Khi phát hiện stylesheet biên dịch dùng nhiều giá trị màu và kích thước gần giống nhau, bạn sẽ thiết kế lint hoặc thống kê CSS để nhận biết token bị dùng sai như thế nào?
Với việc thử theme mới trên trang có nhiều loại component, bạn sẽ chọn visual regression và kiểm thử breakpoint nào để kiểm chứng thay đổi token Sass không phá layout ra sao?
Khi một nhóm cho rằng PostCSS là trình thay thế Sass cho mọi cú pháp SCSS, bạn sẽ phân biệt vai trò của parser, plugin transformation và bước biên dịch tiền xử lý như thế nào?
Với một pipeline PostCSS gồm plugin hỗ trợ nesting, Autoprefixer và minifier, bạn sẽ xác định thứ tự hợp lý và chứng minh ảnh hưởng bằng CSS đầu ra ra sao?
Nếu dự án cần hỗ trợ những trình duyệt cũ theo chính sách doanh nghiệp, bạn sẽ cấu hình Browserslist để Autoprefixer tạo tiền tố tương thích thay vì ghi tay như thế nào?
Khi nâng mục tiêu trình duyệt trong Browserslist làm một số vendor prefix biến mất khỏi CSS đầu ra, bạn sẽ kiểm tra khả năng tương thích và test trên browser thật như thế nào?
Với việc dùng PostCSS preset-env để thử cú pháp CSS mới, bạn sẽ phân biệt phép chuyển đổi cú pháp và polyfill hành vi runtime mà plugin không thể cung cấp như thế nào?
Nếu một tính năng CSS mới có hỗ trợ một phần giữa các browser, bạn sẽ quyết định giữ syntax gốc, thêm fallback hoặc loại tính năng theo dữ liệu hỗ trợ nào như thế nào?
Khi SCSS chứa nested rules và PostCSS cũng bật plugin nesting, bạn sẽ xác định hai giai đoạn có tạo ra chuyển đổi lặp hoặc kết quả selector khác nhau ra sao?
Với custom properties được tham chiếu trong CSS, bạn sẽ kiểm tra tác động của plugin thay biến tại build time lên khả năng đổi theme tại runtime như thế nào?
Khi dùng PostCSS để bổ sung media query theo custom media definitions, bạn sẽ xác định quy tắc fallback cho browser mục tiêu và giới hạn đầu ra cần kiểm chứng ra sao?
Nếu một plugin tự sắp xếp declaration CSS theo thứ tự alphabet, bạn sẽ phát hiện trường hợp fallback declarations phụ thuộc thứ tự bị thay đổi và gây mất tương thích như thế nào?
Khi một thư viện thêm cssnano vào build, bạn sẽ kiểm tra plugin minification có giữ đúng các biến, selector, shorthand và thứ tự cascade nhạy cảm như thế nào?
Với một file CSS có comment chứa thông tin giấy phép, bạn sẽ cấu hình minifier để giảm kích thước mà vẫn giữ đúng comment cần thiết trong gói phát hành như thế nào?
Nếu PostCSS báo lỗi ở file CSS đã qua Sass, bạn sẽ kết hợp source maps giữa các bước để xác định dòng SCSS gốc và nguồn thông báo lỗi như thế nào?
Khi một app Vite dùng postcss.config nhưng framework cũng đưa sẵn plugin PostCSS, bạn sẽ kiểm tra plugin nào chạy hai lần và tác động lên thời gian build ra sao?
Với dự án có các package dùng hai phiên bản PostCSS, bạn sẽ kiểm tra tính tương thích plugin, peer dependency và hiện tượng cấu hình bị bỏ qua như thế nào?
Nếu muốn viết PostCSS plugin riêng để cảnh báo màu viết trực tiếp ngoài bộ design tokens, bạn sẽ duyệt CSS AST, định nghĩa exception và vị trí báo lỗi như thế nào?
Khi một plugin PostCSS thao tác trên node trong AST, bạn sẽ tránh tạo vòng lặp transform vô hạn hoặc thêm lại declaration đã xử lý như thế nào?
Với stylesheet chứa @import CSS từ nhiều nguồn, bạn sẽ xác định plugin resolve đường dẫn và thứ tự hợp nhất trước khi minify để không làm thay đổi cascade ra sao?
Nếu CSS import ảnh và font bằng relative URL, bạn sẽ phân biệt trách nhiệm của PostCSS với bundler trong việc đổi tên asset và sửa URL sau build như thế nào?
Khi một app dùng CSS logical properties để hỗ trợ giao diện RTL, bạn sẽ đánh giá fallback PostCSS tạo ra so với browser native và kiểm thử hai chiều văn bản như thế nào?
Với plugin loại bỏ CSS không sử dụng, bạn sẽ kiểm tra các selector được sinh động qua JavaScript hoặc CMS để tránh xóa style chỉ xuất hiện ở runtime như thế nào?
Nếu PostCSS chạy ổn ở development nhưng thất bại trên CI, bạn sẽ kiểm tra cách tìm config, biến môi trường, working directory và khóa phiên bản plugin như thế nào?
Khi chọn giữa PostCSS xử lý toàn bộ stylesheet và các bước transform do framework tích hợp sẵn, bạn sẽ thiết kế cách đo CSS output, kích thước bundle và chi phí build ra sao?
Với CSS Modules, bạn sẽ giải thích cách tên class cục bộ được chuyển thành mapping trong JavaScript và cách tránh phụ thuộc vào tên hash cụ thể như thế nào?
Khi hai component có cùng class button trong hai file CSS Modules, bạn sẽ kiểm chứng phạm vi class độc lập và trường hợp selector global có thể gây ảnh hưởng chéo như thế nào?
Nếu một component TypeScript import styles từ file .module.css, bạn sẽ thiết kế declaration hoặc plugin tạo typings để phát hiện lỗi gõ sai class ngay trong IDE như thế nào?
Với CSS Modules sử dụng :global để tùy chỉnh một thành phần thư viện, bạn sẽ giới hạn phạm vi selector và tránh vô tình ghi đè class tương tự ở trang khác như thế nào?
Khi cần kết hợp class local với một utility class toàn cục, bạn sẽ xác định ranh giới CSS Modules và cách dựng className trong component sao cho không mất cả hai như thế nào?
Nếu một file CSS Modules dùng composes để tái sử dụng nhiều class, bạn sẽ phân biệt composition với Sass mixin và kiểm tra số selector, số declaration sinh ra như thế nào?
Với composes tham chiếu class từ file CSS Modules khác, bạn sẽ kiểm tra đường import, cấu trúc build và việc đổi tên file có làm gãy composition ra sao?
Khi một component server-rendered tạo class hash khác giữa server và client, bạn sẽ kiểm tra cấu hình localIdentName, build path và phiên bản bundler để chẩn đoán hydration như thế nào?
Nếu một nhóm dùng CSS Modules cùng Sass cho component, bạn sẽ xác định thứ tự compile SCSS, chạy PostCSS và tạo class mapping để kiểu import phản ánh đúng CSS cuối ra sao?
Với một component cần chọn variant theo props như primary và secondary, bạn sẽ dùng mapping class có tên tường minh và đảm bảo variant lạ không trả undefined như thế nào?
Khi component nhận màu tùy biến từ người dùng ở runtime, bạn sẽ kết hợp CSS Modules với custom properties thay vì sinh class động không có trong stylesheet như thế nào?
Nếu một stylesheet dùng selector :global(.theme-dark) để thay đổi component local, bạn sẽ kiểm tra sự phụ thuộc DOM ancestor và cách chọn theme trong các portal như thế nào?
Với nhiều CSS Modules được tách thành lazy chunks, bạn sẽ xác định thứ tự nạp stylesheet và nguy cơ style override khác nhau giữa điều hướng đầu và điều hướng sau như thế nào?
Khi snapshot test của component chứa tên class hash, bạn sẽ chọn cách mock CSS Modules hay chạy build thực để kiểm tra ý nghĩa style mà không tạo snapshot quá mong manh như thế nào?
Nếu một thư viện phát hành component dùng CSS Modules nhưng package.json bỏ qua file CSS khi publish, bạn sẽ kiểm chứng package consumer nhận đủ style và class mapping ra sao?
Với CSS Modules kết hợp CSS custom properties cho theme, bạn sẽ quyết định token nào nằm trong module và token nào phải định nghĩa trên root để tránh phụ thuộc ngầm như thế nào?
Khi bật CSS Modules cho toàn bộ file CSS theo cấu hình bundler, reset và typography global bị local hóa ngoài ý muốn, bạn sẽ thiết kế quy ước tên file để tách phạm vi ra sao?
Nếu một file .module.css sử dụng @keyframes có tên trùng với module khác, bạn sẽ kiểm tra cơ chế local scope của animation name và tương thích khi gọi từ JavaScript như thế nào?
Khi component dùng class từ CSS Modules và thư viện utility để xử lý trạng thái active, bạn sẽ phân tích độ ưu tiên selector cùng thứ tự CSS injection để tránh lỗi chỉ thấy ở production ra sao?
Với CSS Modules ở môi trường web component có Shadow DOM, bạn sẽ quyết định khi nào còn cần class scoping của module và cách phân phối CSS vào shadow root như thế nào?
Nếu TypeScript typings cho CSS Modules được sinh từ tệp source nhưng plugin PostCSS thay tên hoặc loại selector, bạn sẽ thiết kế test đối chiếu mapping cuối cùng với class thực có trong CSS ra sao?
Khi thư viện component đổi tên class nội bộ trong CSS Modules, bạn sẽ xác định mức ổn định API mà consumer được phép dựa vào và cơ chế kiểm thử tránh phụ thuộc cấu trúc nội bộ như thế nào?
Khi Tailwind CSS tạo utility dựa trên nội dung source, bạn sẽ giải thích vì sao class chỉ xuất hiện trong dữ liệu trả về từ API có thể không được đưa vào CSS production như thế nào?
Với một component xây class Tailwind bằng phép nối chuỗi như màu và kích thước động, bạn sẽ thiết kế bảng ánh xạ class tường minh để công cụ nhận diện được như thế nào?
Khi nâng ứng dụng từ Tailwind CSS v3 sang v4, bạn sẽ xác định khác biệt về cấu hình CSS-first, plugin build và cách phát hiện source trước khi thay thế pipeline ra sao?
Với việc định nghĩa màu, font và spacing theo token trong Tailwind CSS, bạn sẽ liên hệ cấu hình theme với CSS custom properties để quản lý nhiều nhãn hàng như thế nào?
Nếu breakpoint responsive của thiết kế không khớp các giá trị Tailwind đang dùng, bạn sẽ cập nhật breakpoints và xác minh giao diện ở vùng cận biên của từng mức ra sao?
Khi một nút cần biến thể hover, focus-visible, disabled và loading, bạn sẽ tổ chức state variants của Tailwind để thể hiện trạng thái chính xác và dễ kiểm tra như thế nào?
Với giao diện có chế độ tối theo hệ điều hành và người dùng cũng có thể chọn thủ công, bạn sẽ xác định chiến lược dark variant và lưu quyền ưu tiên theme ra sao?
Nếu một trang bài viết cần định dạng nội dung HTML dài nhưng toàn bộ app dùng utility-first, bạn sẽ lựa chọn typography plugin hoặc style nội dung có phạm vi riêng như thế nào?
Khi hai nhóm class utility cùng sửa một CSS property trên component, bạn sẽ phân tích thứ tự CSS generated và quy tắc cascade thay vì dựa vào thứ tự chuỗi className ra sao?
Với utility lặp lại trong nhiều component, bạn sẽ quyết định khi nào dùng @apply, khi nào trích component dùng chung và khi nào giữ các class trực tiếp trong markup như thế nào?
Nếu nhà thiết kế yêu cầu giá trị spacing không nằm trong hệ thống token, bạn sẽ quyết định dùng arbitrary value hay mở rộng theme và kiểm tra tác động tới tính nhất quán ra sao?
Khi một utility class nhận giá trị lấy trực tiếp từ input người dùng, bạn sẽ phân biệt CSS property dùng custom variable với việc tạo tên class runtime không được build ra sao?
Với một bộ button gồm nhiều variant và size, bạn sẽ thiết kế API component dùng class mapping để tránh quá nhiều nhánh utility khó đọc và kiểm thử kết hợp biến thể ra sao?
Nếu Tailwind preflight reset thay đổi kiểu nút hoặc heading từ thư viện hiện có, bạn sẽ xác định xung đột giữa base styles và CSS framework thứ hai như thế nào?
Khi kết hợp CSS tự viết với Tailwind layers, bạn sẽ xác định vị trí base, components và utilities để style tùy chỉnh không vô tình mất ưu tiên ra sao?
Với một Tailwind plugin tạo utility và variant riêng cho design system, bạn sẽ xác định hợp đồng tên class và phép kiểm tra CSS cuối đầu ra khi cấu hình thay đổi như thế nào?
Nếu hệ thống CMS có tập class do biên tập viên chọn nhưng tên class không có trong source, bạn sẽ thiết kế danh sách class được cấp phép để CSS production không thiếu style ra sao?
Khi một monorepo dùng Tailwind và có component nằm trong package workspace khác, bạn sẽ cấu hình source detection để CSS build của app nhận diện class trong thư viện ra sao?
Với hệ thống theme có nhiều màu gần giống nhau, bạn sẽ kiểm tra việc team sử dụng token Tailwind thống nhất và giới hạn arbitrary colors trong review như thế nào?
Nếu một giao diện Tailwind dùng icon chỉ truyền đạt trạng thái bằng màu, bạn sẽ bổ sung kiểm tra accessibility, focus và tương phản ở cả theme sáng lẫn tối như thế nào?
Khi xây trang hỗ trợ cả RTL và LTR bằng utilities, bạn sẽ cân nhắc logical properties và variant định hướng để không phải nhân đôi mọi component như thế nào?
Với một dự án dùng plugin PostCSS riêng cho Tailwind v3, bạn sẽ kiểm tra cách tích hợp build khi nâng Tailwind v4 và trường hợp plugin cũ không còn tương thích ra sao?
Nếu một ứng dụng tải template từ package ngoài có chứa utility Tailwind nhưng không được build nhận diện, bạn sẽ thiết kế phép thử CSS production cho các component ít gặp như thế nào?
Khi CSS generated Tailwind lớn hơn kỳ vọng sau nâng cấp, bạn sẽ điều tra source scan, dynamic utilities và CSS imports trước khi kết luận framework quá nặng như thế nào?
Với một component dùng SCSS mixin và Tailwind utilities đồng thời, bạn sẽ phân định trách nhiệm về layout, tokens và variant để tránh hai hệ thống định nghĩa style trùng nhau ra sao?
Khi xây bố cục với Bootstrap grid, bạn sẽ giải thích vai trò container, row và col rồi kiểm chứng gutters và breakpoint khiến cột xuống dòng như thế nào?
Với ứng dụng cần breakpoint khác mặc định Bootstrap, bạn sẽ tùy biến Sass map breakpoint và kiểm tra ảnh hưởng lên grid, utilities và responsive component ra sao?
Nếu một đội muốn đổi màu primary của Bootstrap trước lúc biên dịch Sass, bạn sẽ tổ chức override biến hoặc map đúng giai đoạn và xác minh CSS generated như thế nào?
Khi ứng dụng Bootstrap cần đổi theme tức thì ở runtime, bạn sẽ phân biệt Sass variables với CSS variables của Bootstrap và xác định phần nào thay đổi không cần biên dịch ra sao?
Với giao diện đa nhãn hàng dùng Bootstrap, bạn sẽ thiết kế token riêng và cách nối các giá trị theme vào Bootstrap để tránh phải sửa trực tiếp mã framework như thế nào?
Nếu cần tạo utility Bootstrap riêng cho một nhóm thuộc tính, bạn sẽ sử dụng Utilities API và kiểm tra việc class tạo thêm có làm phình CSS bundle như thế nào?
Khi một Bootstrap modal có JavaScript đi kèm, bạn sẽ quyết định import riêng module JS cần dùng hay toàn bộ bundle và đánh giá dependency như thế nào?
Với một modal Bootstrap được mở qua sự kiện JavaScript, bạn sẽ kiểm tra quản lý focus, Escape, backdrop và trạng thái focus sau khi đóng để đáp ứng accessibility ra sao?
Nếu Bootstrap form dùng class validation nhưng ứng dụng chạy kiểm tra dữ liệu bất đồng bộ, bạn sẽ phân biệt trạng thái CSS, phản hồi người dùng và kiểm tra server như thế nào?
Khi sử dụng tooltip và popover Bootstrap, bạn sẽ đánh giá phụ thuộc positioning, cách khởi tạo, cleanup và trường hợp component bị xóa trước khi đóng ra sao?
Với accordion Bootstrap dùng nhiều mục mở đồng thời, bạn sẽ xác định cách cấu hình behavior collapse và đồng bộ trạng thái ARIA với nội dung hiển thị như thế nào?
Nếu bộ style Bootstrap Reboot làm mất định dạng mặc định từ stylesheet cũ, bạn sẽ xác định phần reset nào ảnh hưởng và xây bộ test hình ảnh để kiểm tra ra sao?
Khi bundler tree-shake JavaScript Bootstrap nhưng CSS vẫn được import toàn bộ, bạn sẽ đánh giá khác biệt giữa tối ưu code JS và cắt nhỏ stylesheet như thế nào?
Với một ứng dụng chỉ dùng grid và vài utilities Bootstrap, bạn sẽ lựa chọn cách import Sass theo thành phần và đánh giá các dependency Sass bắt buộc như thế nào?
Nếu cần giao diện RTL bằng Bootstrap, bạn sẽ xác định cách chọn hoặc xây CSS RTL và kiểm tra các custom styles có dùng giá trị left và right cứng ra sao?
Khi một thư viện component dùng CSS Modules nhưng app dùng Bootstrap global classes, bạn sẽ kiểm tra cascade và xác định phạm vi class nào nên giữ global như thế nào?
Với custom button ghi đè .btn của Bootstrap bằng selector phức tạp, bạn sẽ đánh giá nguồn gốc specificity và thiết kế theme override giảm !important như thế nào?
Nếu codebase chứa hàng trăm bản override CSS cho Bootstrap, bạn sẽ phân loại thay đổi nào có thể chuyển vào Sass variables, CSS custom properties hoặc Utilities API ra sao?
Khi nâng Bootstrap giữa hai major version, bạn sẽ xây danh sách kiểm chứng các class, data attributes, JavaScript plugins và breakpoint để tránh hồi quy giao diện như thế nào?
Với sản phẩm đang dùng cả Tailwind và Bootstrap, bạn sẽ xác định tiêu chí kiến trúc để giữ một hệ thống hoặc tách phạm vi nhằm tránh reset, style trùng và tăng kích thước CSS ra sao?
Khi đưa Stylelint vào dự án đã có nhiều SCSS và CSS Modules, bạn sẽ chọn cấu hình extends, parser và overrides để áp dụng rule phù hợp cho từng loại file như thế nào?
Với một file SCSS chứa Sass variables, mixins và @use, bạn sẽ phân biệt lỗi cú pháp CSS thực sự với cảnh báo unknown at-rule do Stylelint chưa hiểu Sass ra sao?
Nếu Stylelint cảnh báo các at-rule Tailwind hợp lệ trong pipeline hiện tại, bạn sẽ chọn rule hoặc plugin phù hợp thay vì tắt toàn bộ kiểm tra at-rule như thế nào?
Khi một rule Stylelint báo lỗi selector :global hoặc composes của CSS Modules, bạn sẽ tổ chức exception theo phạm vi file để không che lỗi cú pháp CSS thường ra sao?
Với nhiều nhóm cùng chỉnh sửa stylesheet, bạn sẽ quyết định dùng Stylelint để quản lý lỗi semantic và công cụ format để quản lý khoảng trắng, tránh hai công cụ tranh nhau như thế nào?
Nếu autofix của Stylelint thay thứ tự property và làm hỏng các declaration fallback cần ưu tiên, bạn sẽ phân loại rule nào có thể sửa tự động và rule nào chỉ cảnh báo như thế nào?
Khi thêm Stylelint vào codebase cũ có hàng nghìn warning, bạn sẽ lập chiến lược baseline và giới hạn lỗi mới để CI vẫn hữu ích mà không bắt sửa đồng loạt ra sao?
Với rule cấm màu hard-coded ngoài design tokens, bạn sẽ định nghĩa danh sách ngoại lệ cho SVG, transparent hoặc test fixtures và xác minh không tạo quá nhiều false positive như thế nào?
Nếu một developer thêm comment disable cho một rule Stylelint rồi quên bật lại, bạn sẽ triển khai kiểm tra lý do và phạm vi disable để tránh một tệp mất toàn bộ bảo vệ ra sao?
Khi lint stylesheet có class đặt tên theo quy ước BEM, bạn sẽ cấu hình kiểm tra tên selector mà vẫn cho phép class do framework bên ngoài sinh ra như thế nào?
Với bộ rule giới hạn độ sâu nesting và specificity, bạn sẽ xử lý CSS sinh từ SCSS mixins và chọn cách báo lỗi tại source mà không bỏ sót trường hợp quá phức tạp ra sao?
Nếu Stylelint kiểm tra CSS hiện đại như container queries hoặc cascade layers nhưng phiên bản parser quá cũ, bạn sẽ phân biệt lỗi cấu hình với syntax chưa được hỗ trợ như thế nào?
Khi package Stylelint và plugin SCSS nâng major version, bạn sẽ đánh giá các rule bị đổi tên hoặc loại bỏ trước khi kết luận nhiều cảnh báo mới là lỗi code ra sao?
Với một monorepo dùng Stylelint config chia sẻ, bạn sẽ cho phép từng package override rule thế nào để app Tailwind không làm thư viện CSS thuần phải tắt kiểm tra như thế nào?
Khi Stylelint và Autoprefixer cùng xử lý vendor prefixes, bạn sẽ thống nhất ai chịu trách nhiệm tạo prefix và tránh rule cấm prefix xóa luôn fallback cần thiết như thế nào?
Nếu file CSS có hai selector trùng nhưng được dùng để đặt fallback trước feature hiện đại, bạn sẽ cấu hình rule phát hiện duplicate selector mà không xóa nhầm hành vi có chủ đích ra sao?
Với CSS custom properties được định nghĩa ở nhiều theme, bạn sẽ xây bước lint hoặc validation để phát hiện token sai tên và biến không có fallback như thế nào?
Khi một dự án dùng Stylelint trong editor nhưng CI chạy cấu hình khác, bạn sẽ truy nguyên đường config, working directory và phiên bản extension để tái hiện kết quả như thế nào?
Nếu muốn đưa Stylelint thành gate trong pull request, bạn sẽ thiết kế script và mã thoát sao cho warning nghiêm trọng làm CI fail nhưng không làm gián đoạn build không liên quan ra sao?
Với một stylesheet có @supports và media queries phức tạp, bạn sẽ kết hợp lint cùng kiểm thử browser thật để phân biệt cú pháp đúng với hành vi thực tế không tương thích như thế nào?
Khi một ứng dụng dùng Vite và SCSS nhưng cấu hình PostCSS không chạy cho tệp Sass output, bạn sẽ lập phép thử CSS đầu ra và kiểm tra plugin execution order như thế nào?
Với Webpack xử lý file .module.scss, bạn sẽ sắp xếp các loader Sass, PostCSS, CSS Modules và CSS extraction thế nào để module export khớp stylesheet được phát ra?
Nếu dev server dùng style-loader và bản production dùng CSS extraction plugin, bạn sẽ kiểm tra khác biệt thứ tự injection khiến một component bị mất style chỉ trên release như thế nào?
Khi HMR cập nhật SCSS nhưng browser vẫn hiển thị style cũ sau một lần lỗi build, bạn sẽ kiểm tra cache, dependency graph và cơ chế reload của bundler ra sao?
Với ứng dụng chia route thành nhiều chunk, bạn sẽ thiết kế CSS code splitting để những style ít dùng không nằm trong CSS ban đầu mà vẫn có khi người dùng điều hướng như thế nào?
Nếu một route lazy loading nạp stylesheet sau khi component đã render, bạn sẽ tìm nguyên nhân flash of unstyled content và đặt ranh giới tải CSS hợp lý ra sao?
Khi server render HTML trước rồi client hydrate, bạn sẽ đảm bảo CSS critical và CSS Modules class mapping thống nhất để tránh nhấp nháy giao diện hoặc hydration mismatch ra sao?
Với pipeline tạo CSS critical cho trang đầu, bạn sẽ xác định phần nào phải inline, phần nào để tải tiếp và kiểm tra giao diện trên mạng chậm như thế nào?
Nếu một bundler loại unused CSS bằng việc phân tích import, bạn sẽ đảm bảo stylesheet có side effect cần giữ lại không bị tree-shake nhầm trong package như thế nào?
Khi CSS được minify khác nhau giữa dev và production, bạn sẽ kiểm tra những shorthand hoặc reordering tạo lỗi hiếm bằng visual regression và so output như thế nào?
Với stylesheet qua Sass rồi PostCSS rồi minifier, bạn sẽ cấu hình source maps để browser devtools trỏ về SCSS gốc thay vì CSS trung gian ra sao?
Nếu biến môi trường Browserslist khác nhau giữa development và production, bạn sẽ xác định vì sao cùng một SCSS cho ra vendor prefixes khác nhau và chuẩn hóa pipeline như thế nào?
Khi build CSS chứa URL tới font và ảnh với base path tùy môi trường, bạn sẽ kiểm tra bundler rewrite asset path và cache busting để không bị lỗi tải tệp sau deploy ra sao?
Với stylesheet có @import từ CDN ngoài, bạn sẽ đánh giá rủi ro mạng, thứ tự cascade và Content Security Policy trước khi giữ import từ xa trong production như thế nào?
Khi ứng dụng áp Content Security Policy chặt và CSS-in-JS hoặc dev HMR tạo style tag, bạn sẽ phân biệt yêu cầu nonce/hash với CSS tĩnh đã được trích ra như thế nào?
Nếu nhiều micro-frontend cùng tải CSS có reset hoặc class global, bạn sẽ xác định chiến lược scope, cascade layers và isolation để tránh một ứng dụng phá giao diện ứng dụng khác ra sao?
Với giao diện cần RTL, bạn sẽ chọn CSS logical properties hay pipeline tạo stylesheet RTL riêng và kiểm thử các component có layout đảo chiều như thế nào?
Khi Playwright chụp screenshot để kiểm thử CSS, bạn sẽ làm ổn định font loading, animation và kích thước viewport trước khi so ảnh để tránh lỗi flaky như thế nào?
Nếu screenshot regression cho thấy khác biệt vài pixel sau thay đổi Autoprefixer, bạn sẽ phân biệt antialiasing giữa trình duyệt với khác biệt layout thật bằng cách nào?
Với CSS output tăng kích thước sau khi thêm Tailwind plugin và Bootstrap imports, bạn sẽ đo kích thước gzip/brotli, CSS không dùng và thời gian parse để quyết định tối ưu ra sao?
Khi một công cụ báo unused CSS từ dữ liệu crawl trang, bạn sẽ xác định các state, portal, modal và nội dung động chưa được kích hoạt để tránh xóa style cần thiết như thế nào?
Nếu các file CSS có hash tên thay đổi dù nội dung không đổi, bạn sẽ kiểm tra thứ tự build, plugin không xác định và cấu hình asset naming làm giảm cache hit như thế nào?
Với font custom tải chậm trên mạng di động, bạn sẽ liên hệ CSS font-display, preload và fallback metrics với mục tiêu giảm layout shift như thế nào?
Khi một dự án nâng đồng thời Sass, PostCSS, Tailwind và bundler, bạn sẽ chia nhỏ phép thử build, lint, browser compatibility và visual regression để khoanh vùng lỗi như thế nào?
Với một bộ design system cần phát hành CSS cho nhiều ứng dụng, bạn sẽ thiết kế kiểm thử trên bản package đã đóng gói để xác minh class, theme tokens và style chạy đúng ở consumer như thế nào?
