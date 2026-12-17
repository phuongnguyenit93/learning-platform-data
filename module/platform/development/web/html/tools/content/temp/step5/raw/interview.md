Một trang danh mục được tạo từ template HTML với dữ liệu sản phẩm có tên và mô tả do người dùng nhập, bạn sẽ tổ chức escaping để tránh chèn markup không tin cậy như thế nào?
Khi hệ thống dùng layout chung cho header, navigation và footer, bạn sẽ phân chia base template, block nội dung và partial để các trang không lặp cấu trúc như thế nào?
Một template render dữ liệu thiếu trường bắt buộc và âm thầm sinh thẻ trống, bạn sẽ thiết kế validation trước khi render và xử lý lỗi theo ngữ cảnh như thế nào?
Khi một template engine cho phép tự động HTML escaping, bạn sẽ phân biệt output trong text node, HTML attribute, URL và JavaScript context để tránh hiểu sai phạm vi bảo vệ ra sao?
Một component nhận chuỗi HTML đã được biên tập từ CMS, bạn sẽ xác định ranh giới giữa escape, sanitize và nội dung được phép render nguyên dạng như thế nào?
Khi template có điều kiện hiển thị banner theo quyền của user, bạn sẽ giải thích vì sao ẩn nút bằng template không thể thay thế authorization ở backend như thế nào?
Một hệ thống sinh nhiều trang từ cùng data model, bạn sẽ thiết kế partial template cho card để giữ nhất quán semantic HTML mà không khóa cứng kiểu hiển thị ra sao?
Khi component template lồng nhiều lần với dữ liệu đệ quy như menu phân cấp, bạn sẽ kiểm soát độ sâu, điều kiện dừng và cấu trúc ul/li hợp lệ như thế nào?
Một developer ghép chuỗi HTML trong vòng lặp thay vì dùng template, bạn sẽ đánh giá khả năng escape, bảo trì, kiểm thử và chẩn đoán lỗi cú pháp ra sao?
Khi cần sinh attribute class từ nhiều trạng thái sản phẩm, bạn sẽ thiết kế hàm kết hợp class và kiểm tra dữ liệu thay vì nối chuỗi tùy ý như thế nào?
Một template muốn dùng cùng logo và navigation cho nhiều thương hiệu, bạn sẽ xây cơ chế theme context và design tokens mà không nhân bản cả layout ra sao?
Khi render form từ template có trường bắt buộc và thông báo lỗi, bạn sẽ kiểm tra liên kết label với input, aria-describedby và trạng thái validation như thế nào?
Một template tái sử dụng cùng partial form nhiều lần trên một trang khiến id bị trùng, bạn sẽ tạo định danh ổn định theo instance và phát hiện lỗi như thế nào?
Khi dùng macro hoặc helper để sinh bảng HTML, bạn sẽ xác định những phần nào nên là API tái sử dụng và những phần nào nên giữ trong ngữ cảnh trang ra sao?
Một component cho phép truyền tên thẻ động từ dữ liệu CMS, bạn sẽ kiểm tra danh sách tag được phép để không sinh markup nguy hiểm hoặc sai semantics như thế nào?
Một template engine hỗ trợ whitespace trimming quanh block điều kiện, bạn sẽ giải thích tác động lên HTML output, khoảng trắng text và khả năng đọc source ra sao?
Khi dữ liệu đã escape một lần lại được escape trong partial khác, bạn sẽ điều tra hiện tượng double escaping và xác định trách nhiệm escape ở tầng nào như thế nào?
Một trang sinh href từ URL có nguồn bên ngoài, bạn sẽ kiểm tra scheme, host, encoding và nguy cơ javascript: URL trước khi chèn vào attribute như thế nào?
Khi đưa cấu hình JSON vào script tag từ server-rendered template, bạn sẽ xử lý ký tự đặc biệt và tránh kết thúc thẻ script ngoài ý muốn như thế nào?
Một ứng dụng tạo HTML từ template với dữ liệu tiếng Việt và emoji, bạn sẽ kiểm tra encoding UTF-8, charset metadata và quá trình truyền nội dung ra sao?
Một template trả kết quả khác nhau theo locale, bạn sẽ thiết kế quy tắc chọn ngôn ngữ, định dạng ngày số và fallback khi thiếu bản dịch như thế nào?
Khi một tiêu đề bài viết đã chứa ký tự & và dấu ngoặc nhọn, bạn sẽ viết test snapshot nào để xác nhận text hiển thị đúng mà không biến thành HTML entity kép như thế nào?
Một static site generator render hàng nghìn trang từ layout và dữ liệu, bạn sẽ xác định dependency của từng trang để build tăng dần mà không dùng cache sai như thế nào?
Khi template được cập nhật nhưng trang HTML xuất bản vẫn cũ, bạn sẽ theo dõi cache template, build artifact và invalidation của CDN để khoanh vùng lỗi ra sao?
Một pipeline render template thành file HTML, bạn sẽ tổ chức write-to-temp và atomic replacement để tránh người đọc thấy file dở dang khi build thất bại như thế nào?
Khi một trang dùng include partial có side effect truy vấn dữ liệu, bạn sẽ thiết kế lại luồng chuẩn bị view model để template thuần render và dễ kiểm thử ra sao?
Một template dành cho web và email chia sẻ cùng nội dung nhưng yêu cầu CSS khác nhau, bạn sẽ tách data contract khỏi cấu trúc trình bày của từng kênh như thế nào?
Khi danh sách bài viết rỗng, trang template cần hiển thị empty state nhưng không làm mất heading hoặc ngữ nghĩa danh sách, bạn sẽ tổ chức nhánh render thế nào?
Một template hiển thị ảnh từ CMS nhưng thiếu văn bản thay thế, bạn sẽ xác định cách truyền alt text qua content model và kiểm tra trường hợp ảnh trang trí ra sao?
Khi hệ thống sinh bảng giá từ dữ liệu số, bạn sẽ định dạng đơn vị tiền tệ và thập phân trước hay trong template để giữ đúng locale và tránh trộn logic như thế nào?
Một template chứa nested anchor hoặc button trong anchor do partial lồng nhau, bạn sẽ thiết kế hợp đồng component và kiểm tra HTML sau render để ngăn lỗi ra sao?
Khi tạo trang landing page từ nhiều section tùy chọn, bạn sẽ giữ thứ tự heading hợp lý và tránh sinh nhiều h1 chỉ do từng section có template riêng như thế nào?
Một trang có nội dung dynamic được inject sau khi server render template, bạn sẽ kiểm tra tính nhất quán giữa HTML ban đầu và cập nhật DOM để tránh duplicate id ra sao?
Khi template compile tại runtime có lỗi cú pháp và chỉ xuất hiện trên một route hiếm, bạn sẽ tổ chức lint, compile-time checks hoặc smoke tests trước deploy như thế nào?
Một dữ liệu từ API chứa HTML comment hoặc ký tự điều khiển, bạn sẽ đặt bước chuẩn hóa, escape và encoding như thế nào trước khi đưa vào markup đầu ra?
Khi chọn một template engine, bạn sẽ đánh giá hỗ trợ autoescape, inheritance, partials, giới hạn biểu thức và khả năng cache để tránh nhúng logic nghiệp vụ ra sao?
Một nhóm dùng template partial để tạo nút CTA ở nhiều trang nhưng văn bản và URL đến từ những nguồn khác nhau, bạn sẽ thiết kế tham số và quy tắc validation ra sao?
Một hệ thống tạo trang có metadata title và description dựa trên template nhưng dữ liệu quá dài hoặc trống, bạn sẽ thiết kế fallback và kiểm tra HTML head như thế nào?
Một website cho phép biên tập viên viết Markdown có HTML nhúng, bạn sẽ quyết định quy tắc cho phép raw HTML và nơi sanitize trước khi xuất bản như thế nào?
Khi chuyển Markdown thành HTML, bạn sẽ phân biệt giai đoạn parse AST, transform và render để kiểm soát heading, link và ảnh như thế nào?
Một CMS lưu bài viết dưới dạng Markdown nhưng thay renderer làm khác heading ID, bạn sẽ kiểm thử tác động tới deep links và mục lục như thế nào?
Khi nhiều bài viết có tiêu đề giống nhau trên cùng trang, bạn sẽ sinh slug heading ổn định và xử lý va chạm để anchor không trùng như thế nào?
Một biên tập viên tạo link tương đối trong Markdown rồi bài viết được chuyển sang đường dẫn khác, bạn sẽ thiết kế bước resolve URL để tránh link hỏng ra sao?
Khi Markdown render ký pháp bảng và task list khác nhau giữa các parser, bạn sẽ xác định dialect được hỗ trợ và viết fixture kiểm thử tính tương thích như thế nào?
Một hệ thống nhận Markdown từ nhiều nguồn với line ending và encoding khác nhau, bạn sẽ chuẩn hóa đầu vào sao cho không làm hỏng code block và nội dung tiếng Việt như thế nào?
Một bài viết có fenced code block chứa ký tự HTML đặc biệt, bạn sẽ kiểm tra việc escape text code và sự tách biệt với HTML markup như thế nào?
Khi plugin syntax highlighting tạo HTML cho code block, bạn sẽ kiểm soát escaping, class names và khả năng copy nội dung gốc từ block như thế nào?
Một bài Markdown có ảnh dùng đường dẫn tương đối và không có alt text, bạn sẽ bổ sung quy tắc kiểm tra ảnh, asset manifest và trường nội dung thay thế ra sao?
Khi chuyển Markdown thành HTML phục vụ tài liệu kỹ thuật, bạn sẽ giữ cấu trúc heading theo cấp và kiểm tra heading bỏ cấp thay vì chỉ xét kích thước chữ như thế nào?
Một bài viết chứa inline HTML script và event-handler attributes, bạn sẽ thiết kế allowlist sanitization nhằm giữ nội dung cần thiết mà không tạo XSS như thế nào?
Một sanitizer loại thẻ script nhưng giữ URL javascript: trong href, bạn sẽ giải thích vì sao lọc theo tag chưa đủ và bổ sung kiểm tra URL ra sao?
Một pipeline chuyển Markdown sang HTML rồi lại sanitize khiến một số link bị mất thuộc tính target, bạn sẽ xác định thứ tự xử lý và chính sách allowed attributes như thế nào?
Một tác giả muốn chèn video iframe trong bài CMS, bạn sẽ đánh giá trusted embed providers, sandbox, referrerpolicy và các phương án thay thế như thế nào?
Khi Markdown từ CMS có nhúng SVG inline, bạn sẽ xác định rủi ro bảo mật và quyết định sanitize SVG, dùng asset riêng hay chặn inline như thế nào?
Một CMS lưu nội dung bằng rich-text JSON thay vì HTML, bạn sẽ thiết kế renderer theo node types để bảo toàn semantics và tránh các node lạ gây crash ra sao?
Một bài viết CMS được lưu ở phiên bản schema cũ thiếu trường caption, bạn sẽ xây cơ chế migration hoặc fallback để vẫn render hợp lệ mà không âm thầm mất dữ liệu như thế nào?
Khi CMS cung cấp các block quote, callout và code demo, bạn sẽ xác định mapping từng block sang semantic HTML phù hợp thay vì gói tất cả trong div như thế nào?
Một component được dùng trong Markdown mở rộng như MDX, bạn sẽ đánh giá sự khác biệt giữa nội dung không tin cậy và mã có khả năng thực thi như thế nào?
Khi biên tập viên chỉnh sửa slug của bài đã xuất bản, bạn sẽ đồng bộ canonical URL, redirect và cập nhật liên kết nội bộ để tránh gãy đường dẫn ra sao?
Một CMS headless trả dữ liệu bằng API và cần render nhiều ngôn ngữ, bạn sẽ chọn fallback cho thiếu bản dịch, hreflang và slug của từng locale như thế nào?
Khi dữ liệu CMS có lịch xuất bản và gỡ bài theo múi giờ khác server, bạn sẽ thiết kế kiểm tra trạng thái theo timezone và cache invalidation ra sao?
Một pipeline build tĩnh lấy dữ liệu từ CMS nhưng bị mất mạng giữa chừng, bạn sẽ thiết kế retry, timeout, caching và quy tắc dùng bản nội dung cũ ra sao?
Khi CMS webhook báo bài viết thay đổi, bạn sẽ quyết định build lại trang nào và ngăn sự kiện lặp tạo nhiều lượt deploy không cần thiết như thế nào?
Một bài viết được rút khỏi CMS nhưng file HTML cũ còn trên CDN, bạn sẽ thiết kế cleanup build output và chiến lược cache purge thế nào để không tiếp tục công bố bài ra sao?
Khi người dùng tải ảnh lên CMS với tên file chứa dấu cách và Unicode, bạn sẽ chuẩn hóa asset path, URL encoding và lưu tên hiển thị riêng như thế nào?
Một ảnh từ CMS có kích thước quá lớn làm trang tải chậm, bạn sẽ phối hợp bước xử lý asset, srcset, sizes và HTML width/height để giảm layout shift ra sao?
Khi biên tập viên tự đặt title, description và social preview, bạn sẽ kiểm tra độ dài, metadata trùng và fallback khi thiếu trường trước phát hành như thế nào?
Một landing page tổng hợp block từ nhiều tác giả tạo ra nhiều thẻ h1, bạn sẽ thiết kế quy ước content schema và validate heading structure ở đầu ra như thế nào?
Khi một CMS cho phép nhập HTML tùy ý vào vùng quảng bá, bạn sẽ tách phạm vi tin cậy và áp dụng CSP, sanitizer hoặc sandbox phù hợp như thế nào?
Một hệ thống cần xuất bản cả trang preview và trang production, bạn sẽ ngăn nội dung nháp bị index hoặc lộ qua URL công khai trong quá trình preview như thế nào?
Khi preview CMS và bản HTML published hiển thị khác nhau vì CSS hoặc renderer version, bạn sẽ tổ chức kiểm thử parity và khóa version toolchain như thế nào?
Một pipeline Markdown thêm plugin chuyển link ngoại thành target="_blank", bạn sẽ kiểm tra rel phù hợp và trải nghiệm keyboard, screen reader trước xuất bản ra sao?
Khi nội dung Markdown chứa bảng rất rộng trên điện thoại, bạn sẽ quyết định wrapper cuộn, header scope và sự cân bằng giữa responsive và semantics như thế nào?
Một hệ thống cần sinh RSS hoặc sitemap từ CMS cùng HTML pages, bạn sẽ thiết kế nguồn dữ liệu canonical để tránh bài chưa xuất bản lọt vào feed như thế nào?
Khi nội dung bài viết có code example chứa dấu ngoặc nhọn của template engine, bạn sẽ tổ chức escaping hoặc raw block để render đúng ký tự cho người đọc như thế nào?
Một trang bài viết có các chú thích cuối trang được plugin Markdown tạo, bạn sẽ kiểm tra id, backlink và thứ tự đọc bằng bàn phím hoặc screen reader ra sao?
Khi dữ liệu nội dung CMS có đường dẫn external asset với protocol tương đối, bạn sẽ chuẩn hóa URL và đánh giá chính sách HTTPS, CDN, content security ra sao?
Một content pipeline muốn truy xuất nguồn gốc của HTML đã render, bạn sẽ thiết kế manifest liên kết source revision, CMS version, renderer version và build hash như thế nào?
Khi một developer nhập abbreviation Emmet để tạo danh sách nhiều mục, bạn sẽ giải thích cách dùng phép nhân, quan hệ cha-con và sibling để sinh markup nhất quán như thế nào?
Một snippet Emmet tạo nhiều input nhưng mọi input mang cùng id, bạn sẽ thiết kế numbering token hoặc bước chỉnh sửa để tránh trùng id như thế nào?
Khi dùng Emmet để tạo table với nhiều tr và td, bạn sẽ kiểm tra output về th, caption và header associations thay vì chỉ tin cấu trúc được sinh ra như thế nào?
Một nhóm dùng Emmet abbreviations dài trong component markup, bạn sẽ đánh giá giới hạn của shorthand về khả năng đọc, sửa code và kiểm soát semantics ra sao?
Khi tạo nav>ul>li bằng Emmet, bạn sẽ quyết định có cần thêm landmark label và thẻ anchor với href để thành navigation thực sự hữu dụng như thế nào?
Một Emmet abbreviation tạo thẻ div ở mọi vị trí thay vì các phần tử semantic, bạn sẽ thiết kế review checklist để chọn header, main, section hoặc article ra sao?
Khi developer dùng Emmet để sinh form lặp nhiều trường, bạn sẽ xác định cách bảo đảm name, label, id và autocomplete tokens khớp mỗi trường như thế nào?
Một Emmet snippet sinh img không có alt và kích thước, bạn sẽ bổ sung kiểm tra template và quy ước dữ liệu ảnh nhằm giảm lỗi accessibility cùng layout shift ra sao?
Bạn sẽ hướng dẫn cách kết hợp Emmet với user-defined snippets trong editor để tạo các mẫu HTML hợp lệ, nhưng vẫn cho phép thay đổi nội dung theo ngữ cảnh ra sao?
Khi Emmet abbreviation được mở rộng nhầm trong vùng JSX hoặc template syntax, bạn sẽ kiểm tra language mode, syntax profile và các cấu hình editor như thế nào?
Một nhóm có thành viên dùng nhiều editor khác nhau, bạn sẽ quản lý quy ước Emmet snippet chung mà không phụ thuộc vào shortcut cá nhân ra sao?
Khi một trang email cần markup table-based, bạn sẽ thiết kế Emmet snippet cho layout bảng mà vẫn bắt buộc kiểm tra accessibility của role và bảng trang trí như thế nào?
Một developer dùng Emmet để tạo nhiều thẻ a với href="#", bạn sẽ rà soát các placeholder link trước khi xuất bản và ngăn tương tác giả như thế nào?
Khi các đoạn template sinh từ Emmet được copy qua nhiều trang, bạn sẽ xác định lúc nào phải trích ra partial/component để không duy trì nhiều bản sao như thế nào?
Một snippet tạo card có heading h3 cố định nhưng được dùng ở vị trí khác cấp, bạn sẽ thiết kế tham số hoặc yêu cầu kiểm tra heading hierarchy sau expand ra sao?
Khi editor tự động đổi cú pháp abbreviation Emmet theo file extension, bạn sẽ xây bài kiểm tra mẫu để tránh sản phẩm phụ thuộc configuration cá nhân ra sao?
Prettier định dạng lại HTML nhưng phá kỳ vọng khoảng trắng trong nội dung inline, bạn sẽ phân biệt whitespace của HTML với quyết định format và tìm cấu hình phù hợp như thế nào?
Một file HTML sinh từ template được Prettier format lại và có diff rất lớn, bạn sẽ quyết định nơi format source template và nơi chỉ validate output để giảm nhiễu như thế nào?
Khi nhiều developer dùng Prettier với phiên bản khác nhau làm commit thay đổi qua lại, bạn sẽ khóa version, lưu cấu hình và tổ chức CI check như thế nào?
Một dự án có cả HTML, Markdown, JSON và CSS, bạn sẽ thiết kế Prettier config, overrides và ignore rules để định dạng đúng từng loại file ra sao?
Khi dùng Prettier trong monorepo có nhiều package, bạn sẽ quyết định scope của cấu hình chung và cấu hình riêng để tránh mâu thuẫn formatter như thế nào?
Một đoạn HTML chứa whitespace có ý nghĩa trong pre, code hoặc nội dung đa ngôn ngữ, bạn sẽ kiểm tra kết quả formatter bằng snapshot và browser render ra sao?
Bạn sẽ phân biệt htmlWhitespaceSensitivity trong Prettier với chính quy tắc xử lý whitespace của trình duyệt để tránh đổi hiển thị ngoài ý muốn như thế nào?
Một template chứa cú pháp riêng của engine khiến Prettier parser không hiểu, bạn sẽ quyết định parser plugin, vùng ignore hoặc lint riêng trước khi format như thế nào?
Khi developer đặt prettier-ignore trên một node HTML phức tạp, bạn sẽ quy định trường hợp ngoại lệ hợp lý và tránh biến ignore thành nơi che giấu mã khó đọc ra sao?
Một file HTML được format nhưng vẫn chứa div lồng sai hoặc attribute sai ngữ nghĩa, bạn sẽ giải thích ranh giới trách nhiệm của Prettier so với HTML validator ra sao?
Khi Prettier cho kết quả khác ESLint hoặc style linter, bạn sẽ phân tách quy tắc format với quy tắc correctness và tổ chức thứ tự chạy trong CI như thế nào?
Một nhóm muốn bắt buộc format trước commit nhưng vẫn cần thao tác nhanh, bạn sẽ kết hợp editor format-on-save, pre-commit hook và CI validation ra sao?
Khi commit một tài liệu Markdown có code fences với ngôn ngữ lạ, bạn sẽ kiểm soát Prettier embedded language formatting để không làm thay đổi ví dụ mã sai mục đích như thế nào?
Một editor bật format-on-save cho HTML generated output khiến file tự đổi sau build, bạn sẽ cấu hình generated directories và .prettierignore như thế nào?
Khi Prettier đổi dấu nháy của attribute nhưng template engine nhúng expression phức tạp, bạn sẽ xây test bảo đảm output cuối vẫn đúng như thế nào?
Một nhóm muốn tách PR chỉ sửa format khỏi PR sửa nội dung CMS, bạn sẽ tạo quy tắc review và giới hạn thay đổi để dễ xác định lỗi như thế nào?
Khi HTML template có newline và indentation khó đọc nhưng kết quả render phụ thuộc khoảng trắng giữa inline elements, bạn sẽ lựa chọn cách thể hiện khoảng trắng tường minh ra sao?
Bạn sẽ xây lệnh npm hoặc package script chạy Prettier --check cho templates và Markdown thế nào để exit code lỗi khiến pipeline dừng đúng lúc ra sao?
Một developer chạy Prettier --write trên toàn repo gây đổi file vendor và artifact build, bạn sẽ thiết kế glob, ignore và vùng sở hữu source files như thế nào?
Khi phiên bản Prettier được nâng cấp và xuất hiện nhiều thay đổi format, bạn sẽ tổ chức thử nghiệm trên fixtures HTML/Markdown và kế hoạch rollout ra sao?
Một dự án dùng editor snippets kết hợp Prettier nhưng snippet tạo markup có tên class sai quy ước, bạn sẽ gắn kiểm tra lint vào luồng soạn thảo thay vì trông chờ formatter như thế nào?
Khi muốn tạo boilerplate HTML mới qua Emmet, bạn sẽ kiểm tra viewport metadata, lang, charset, title và landmarks nào trước khi coi file sẵn sàng phát hành ra sao?
Bạn sẽ phân biệt lợi ích của Emmet đối với tốc độ soạn thảo và của Prettier đối với định dạng đồng nhất với công việc kiểm tra chất lượng HTML thực sự như thế nào?
Một static site build thành công nhưng trang HTML có thẻ đóng sai thứ tự, bạn sẽ chọn HTML validator và tích hợp việc kiểm tra toàn bộ output vào CI như thế nào?
Khi HTML parser của browser tự sửa cây DOM từ markup không hợp lệ, bạn sẽ phân biệt source HTML với DOM thực tế để xác định lỗi render ra sao?
Một file HTML thiếu doctype nhưng vẫn hiển thị được, bạn sẽ giải thích ảnh hưởng của quirks mode và cách thêm test kiểm tra boilerplate chuẩn như thế nào?
Một template tạo nhiều phần tử có cùng id ở các section, bạn sẽ phát hiện duplicate id và đánh giá hậu quả đối với label, fragment link và JavaScript như thế nào?
Một trang chứa nested interactive elements như button bên trong anchor, bạn sẽ xác định vì sao cấu trúc này có vấn đề và đổi sang thành phần có nghĩa phù hợp như thế nào?
Một validator báo thẻ li nằm ngoài ul hoặc ol sau khi render partial, bạn sẽ truy tìm lỗi ranh giới giữa các template thay vì chỉ sửa output đã build ra sao?
Khi một HTML validator báo lỗi attribute không hợp lệ trên một element tùy biến, bạn sẽ phân biệt native HTML attributes, data-* và Web Components ra sao?
Một nhóm dùng HTML checker nhưng quá nhiều cảnh báo không liên quan, bạn sẽ phân loại lỗi chặn release, cảnh báo cần review và ngoại lệ có tài liệu như thế nào?
Khi một site có hàng nghìn trang HTML sinh tự động, bạn sẽ thiết kế report lỗi có file path, source mapping và vị trí template để editor sửa đúng nguồn ra sao?
Một trang khai báo lang="en" nhưng nội dung chính tiếng Việt, bạn sẽ kiểm tra ngôn ngữ tài liệu và ngôn ngữ của đoạn chuyển ngữ trong HTML như thế nào?
Một trang không có title hoặc title giống nhau trên nhiều URL, bạn sẽ thiết kế rule kiểm tra metadata và trường hợp các trang phân trang có tiêu đề khác nhau như thế nào?
Một trang có navigation, main và footer nhưng nhiều landmark main do component lồng nhau, bạn sẽ rà soát semantic landmark hierarchy như thế nào?
Khi heading của bài CMS nhảy từ h2 lên h5 vì tác giả chọn kiểu chữ, bạn sẽ xây validator hoặc content guideline để sửa hierarchy thay vì dùng CSS bù ra sao?
Một ảnh chứa thông tin biểu đồ nhưng alt chỉ ghi "hình ảnh", bạn sẽ đánh giá chất lượng text alternative và nơi đặt mô tả dữ liệu chi tiết như thế nào?
Khi ảnh chỉ trang trí và được render từ CMS, bạn sẽ phân biệt alt rỗng với thiếu alt attribute và xây rule để tránh screen reader đọc tên file như thế nào?
Một form có input được đánh dấu placeholder nhưng không có label rõ ràng, bạn sẽ kiểm tra accessible name và cách liên kết label, id, aria-label như thế nào?
Khi nhiều form field dùng cùng aria-describedby trỏ đến một id bị trùng, bạn sẽ xác định hậu quả và thiết kế kiểm tra reference target ra sao?
Một nút icon chỉ có SVG và không có accessible name, bạn sẽ thiết kế kiểm tra tên có thể truy cập cho button mà không dựa vào tooltip như thế nào?
Khi một component ẩn nội dung bằng aria-hidden="true" nhưng bên trong vẫn có nút focusable, bạn sẽ phát hiện xung đột accessibility tree với keyboard focus ra sao?
Một trang có bảng số liệu với nhiều hàng và cột, bạn sẽ dùng caption, th, scope hoặc headers để công nghệ hỗ trợ hiểu quan hệ dữ liệu như thế nào?
Khi một bảng chỉ được dùng để tạo layout trong email HTML, bạn sẽ xác định trường hợp cần role="presentation" và cách tránh ảnh hưởng tới data table thực sự ra sao?
Một trang dùng div với onClick để giả làm button, bạn sẽ giải thích những kiểm tra keyboard, focus và semantics nào dễ bị bỏ sót so với button thật như thế nào?
Khi một liên kết hiển thị text "Xem thêm" lặp nhiều lần, bạn sẽ đánh giá tên liên kết trong ngữ cảnh screen reader và tạo mô tả đích rõ ràng như thế nào?
Một kiểm tra accessibility tự động không báo lỗi nhưng màn hình đọc sai thứ tự, bạn sẽ kết hợp keyboard-only, screen reader và DOM inspection để điều tra ra sao?
Khi trang có liên kết nhảy tới nội dung chính, bạn sẽ thiết kế skip link, focus visibility và fragment target để người dùng bàn phím sử dụng được như thế nào?
Một trang có video tự động phát và không có captions, bạn sẽ phân loại yêu cầu tiếp cận cho audio/video và kiểm tra điều kiện hiển thị controls như thế nào?
Một biểu mẫu đánh dấu lỗi chỉ bằng màu đỏ, bạn sẽ đảm bảo error message được liên kết và thông báo phù hợp với screen reader như thế nào?
Một link checker thấy href="/docs" tồn tại trên dev server nhưng lỗi khi xuất bản dưới base path "/help", bạn sẽ kiểm thử URL resolution ở môi trường phát hành ra sao?
Khi site có đường dẫn tương đối, root-relative và absolute trong cùng build, bạn sẽ thiết kế link resolver để phát hiện target nội bộ không tồn tại như thế nào?
Một link trỏ tới #installation trên trang khác nhưng phần heading ID đã đổi, bạn sẽ kiểm tra fragment targets xuyên trang thay vì chỉ kiểm tra HTTP status ra sao?
Khi website gọi external URLs trong link check và nhận 429 hoặc timeout, bạn sẽ phân loại lỗi tạm thời, retry có giới hạn và trường hợp miễn trừ ra sao?
Một link cũ trả 301 nhiều chặng rồi chuyển sang trang đăng nhập, bạn sẽ xác định tiêu chí xem liên kết vẫn hữu ích hay cần cập nhật URL như thế nào?
Khi link checker đánh dấu mailto: hoặc tel: là hỏng vì không phải HTTP, bạn sẽ thiết kế quy tắc theo scheme mà vẫn kiểm tra cú pháp cơ bản ra sao?
Một bài CMS chứa URL tới máy chủ staging hoặc localhost, bạn sẽ dùng kiểm tra link để chặn các hostname không được phép trước release như thế nào?
Khi link external bị đổi sang trang độc hại, bạn sẽ kết hợp kiểm tra domain allowlist và quy trình xác minh nguồn tin để giảm nguy cơ như thế nào?
Một trang có link download không có file trong artifact publish, bạn sẽ kiểm tra asset manifest, MIME type và đường dẫn cuối cùng trên CDN ra sao?
Khi trang dùng srcset chứa nhiều đường dẫn ảnh, bạn sẽ mở rộng asset checker để phát hiện cả những biến thể không xuất hiện trong thuộc tính src như thế nào?
Một thẻ script hoặc stylesheet link có URL sai nhưng link checker chỉ đọc anchor href, bạn sẽ thiết kế kiểm tra tất cả HTML resource references như thế nào?
Khi một website sinh canonical URL trỏ nhầm sang domain cũ, bạn sẽ thêm rule xác minh origin, canonical self-consistency và redirect trong pipeline ra sao?
Một sitemap chứa URL đã trả 404 hoặc bị noindex, bạn sẽ đối chiếu sitemap với các trang publish và chính sách index để phát hiện mâu thuẫn như thế nào?
Khi HTML bị sanitize làm mất id gắn với aria-labelledby, bạn sẽ kiểm thử quan hệ tham chiếu accessibility sau bước sanitize chứ không chỉ trước khi render như thế nào?
Một document được browser render không lỗi nhưng validator báo nhiều thẻ đóng sai, bạn sẽ phân biệt khả năng tự phục hồi HTML parser với mức chất lượng cần có để phát hành ra sao?
Khi markup email có thẻ không được một mail client hỗ trợ nhưng validator chuẩn vẫn báo hợp lệ, bạn sẽ thiết kế vòng kiểm thử client-specific ngoài kiểm tra cú pháp như thế nào?
Một nhóm muốn đặt ngưỡng chặn phát hành theo accessibility audit, bạn sẽ cân nhắc phạm vi tự động hóa, mức nghiêm trọng và trách nhiệm review thủ công ra sao?
Một email marketing được dựng từ cùng nội dung CMS với website nhưng hiển thị lệch trên Outlook, bạn sẽ xác định khác biệt rendering engine và chiến lược template email như thế nào?
Khi HTML email dùng CSS Grid và một số mail client bỏ qua hoàn toàn, bạn sẽ lựa chọn table-based layout và cách tạo fallback tương thích ra sao?
Một email HTML cần hoạt động khi hình ảnh bị chặn, bạn sẽ thiết kế alt text, nội dung văn bản thật và CTA đủ rõ dù không tải ảnh như thế nào?
Khi build email từ template, bạn sẽ thiết kế phần text/plain tương đương để người nhận hoặc hệ thống lọc thư vẫn đọc hiểu nội dung như thế nào?
Một newsletter có dark mode nhưng mail client tự đổi màu, bạn sẽ thử nghiệm màu nền, màu chữ, logo và icon trong những môi trường khác nhau như thế nào?
Khi nhiều mail client loại bỏ CSS trong head hoặc selector phức tạp, bạn sẽ đánh giá bước inline CSS và giới hạn của inline style ra sao?
Một email có nút CTA tạo bằng background và padding nhưng Outlook hiển thị sai, bạn sẽ cân nhắc bulletproof button và kiểm tra graceful fallback như thế nào?
Một template email tạo link tracking cho từng người nhận, bạn sẽ quản lý URL encoding, domain tin cậy và tránh đưa dữ liệu cá nhân vào query string không cần thiết như thế nào?
Khi HTML email bị cắt vì kích thước nội dung quá lớn, bạn sẽ giảm markup lặp, CSS inline dư thừa và kiểm tra nội dung quan trọng vẫn xuất hiện ra sao?
Một email transactional dùng dữ liệu đặt hàng nhập từ người dùng, bạn sẽ kiểm tra escaping trong cả HTML body lẫn text/plain để không sinh nội dung nguy hiểm ra sao?
Khi email chứa bảng thông tin giao dịch thật, bạn sẽ phân biệt bảng dữ liệu với bảng bố cục và gắn caption, header associations phù hợp như thế nào?
Một email có nhiều khối nội dung được tùy chọn bằng CMS nhưng trên điện thoại không co lại đúng, bạn sẽ thiết kế fluid width và kiểm thử breakpoint theo mail client ra sao?
Khi ảnh logo trong email dùng URL tương đối như trên website, bạn sẽ giải thích vì sao cần asset URLs phù hợp email client và kiểm tra đường dẫn ra sao?
Một mail client không hỗ trợ font web được chọn, bạn sẽ thiết kế font stack và kiểm tra độ dài CTA, xuống dòng, chiều rộng bảng khi fallback như thế nào?
Một chiến dịch email gửi nhiều ngôn ngữ có trường unsubscribe và thông tin tổ chức bắt buộc, bạn sẽ đảm bảo chúng không bị loại khỏi template theo locale như thế nào?
Một email có nút chỉ là ảnh không kèm link text, bạn sẽ kiểm tra khả năng truy cập bằng bàn phím và trải nghiệm khi ảnh bị chặn như thế nào?
Một dịch vụ render email tạo ra HTML hợp lệ nhưng khác nhiều giữa Gmail, Outlook và Apple Mail, bạn sẽ xây ma trận screenshot và kiểm thử client nào trước ra sao?
Khi email template có dữ liệu sản phẩm trống hoặc lỗi định dạng tiền tệ, bạn sẽ tổ chức preview fixtures, validation và fallback trước khi gửi thật như thế nào?
Một nhóm cần xem preview trước khi gửi hàng loạt email, bạn sẽ thiết kế bước approve, version template và xác nhận sample data không phải thông tin thật như thế nào?
Một trang website được sinh bằng static site generator rồi đẩy lên CDN, bạn sẽ xác định thứ tự build, validate HTML, kiểm tra link, kiểm thử accessibility và publish như thế nào?
Khi một build có nhiều bước nhưng link checker chạy trước khi tất cả HTML pages được sinh xong, bạn sẽ tổ chức dependency graph và staging artifact như thế nào?
Một dự án yêu cầu trang lỗi 404 và robots.txt có mặt trong artifact cuối, bạn sẽ thêm những kiểm tra nào ngoài việc đếm số file HTML được tạo ra như thế nào?
Một deployment xuất bản HTML mới trong khi asset CSS cũ bị CDN cache, bạn sẽ sử dụng asset fingerprinting và chính sách cache để tránh hiển thị sai ra sao?
Khi phát hiện một bài CMS đã xuất bản chứa nội dung không được phép, bạn sẽ thiết kế rollback artifact và invalidation cache để gỡ bỏ nhanh như thế nào?
Một nhóm deploy thư mục HTML bằng cách ghi đè file từng cái trên máy chủ, bạn sẽ phân tích nguy cơ trạng thái nửa cũ nửa mới và phương án atomic release như thế nào?
Khi site được xuất bản dưới subpath thay vì domain root, bạn sẽ xác minh base URL, canonical links, href/src và sitemap trước khi mở public như thế nào?
Một pipeline chạy HTML validator trên file source template và bỏ qua output đã render, bạn sẽ giải thích vì sao cần kiểm tra cả hai tầng và lựa chọn lỗi chặn release như thế nào?
Khi checker báo hàng trăm lỗi do cùng một partial tạo ra, bạn sẽ nhóm lỗi theo source template, mức nghiêm trọng và số trang ảnh hưởng để ưu tiên sửa như thế nào?
Một dự án sử dụng link checker từ CI khiến build thất bại do website đối tác tạm thời không truy cập được, bạn sẽ thiết kế phân biệt kiểm tra nội bộ bắt buộc và external link audit như thế nào?
Khi kiểm tra accessibility tự động bắt được lỗi thiếu alt nhưng bỏ sót câu chữ mô tả ảnh không phù hợp, bạn sẽ kết hợp audit thủ công với test tự động ra sao?
Một trang có lỗi hiển thị chỉ ở mobile do image không có intrinsic dimensions, bạn sẽ thêm visual regression và layout stability tests vào pipeline như thế nào?
Khi HTML emails được build riêng với website, bạn sẽ đảm bảo mọi template email có fixture và test gửi preview mà không sử dụng danh sách khách hàng thật như thế nào?
Một site có trang nội dung độc lập nhưng cần offline backup, bạn sẽ thiết kế export manifest và kiểm tra toàn bộ assets có thể mở khi không có CMS backend ra sao?
Khi một bản build không còn deterministic vì renderer và plugin được cập nhật không khóa version, bạn sẽ tổ chức dependency lock, artifact hash và kiểm thử tái lập ra sao?
Một hệ thống cần kiểm tra link hỏng định kỳ sau release chứ không chỉ lúc CI, bạn sẽ phân định cách báo lỗi, phân loại lỗi bên thứ ba và trách nhiệm sửa ra sao?
Khi một website thay đổi cấu trúc URL hàng loạt, bạn sẽ lập mapping redirect, kiểm tra status code, canonical và các anchor nội bộ trước khi công bố ra sao?
Một trang được tạo từ CMS có chứa nhiều iframe từ dịch vụ khác nhau, bạn sẽ rà soát loading, title, sandbox và quyền riêng tư ở bước kiểm tra HTML như thế nào?
Một quy trình xuất bản cần chứng minh trang đã qua kiểm tra, bạn sẽ thiết kế QA summary gồm số trang, số link lỗi, vấn đề accessibility và version toolchain như thế nào?
Khi một deploy vừa hoàn tất, bạn sẽ chạy smoke tests trên URL thật để xác nhận status, content-type, internal links và những landmark chính thay vì chỉ tin artifact local như thế nào?
Một nhóm chuẩn bị bàn giao site generator cho người mới, bạn sẽ tài liệu hóa cách chạy Emmet/Prettier, render template, lấy CMS content và QA pipeline để kết quả nhất quán ra sao?
