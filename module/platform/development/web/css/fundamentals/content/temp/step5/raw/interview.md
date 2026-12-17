Một giao diện có quy tắc từ reset, thư viện UI và stylesheet của ứng dụng cùng tác động lên một nút, bạn sẽ giải thích quá trình cascade xác định declaration thắng như thế nào?
Khi hai declaration cùng áp dụng cho một phần tử nhưng thuộc các cascade origin khác nhau, bạn sẽ phân tích vai trò của origin, importance, layer và specificity trước thứ tự nguồn ra sao?
Một dự án dùng @layer reset, base, components và overrides, bạn sẽ thiết kế thứ tự layer để việc thêm thành phần mới không phải tăng specificity liên tục như thế nào?
Trong cascade layers, declaration normal ở layer khai báo sớm và layer muộn được ưu tiên ra sao, và điều đó thay đổi thế nào với declaration !important?
Một thành phần có style inline và stylesheet dùng !important, bạn sẽ mô tả trường hợp nào declaration bên ngoài có thể thắng inline style theo cascade như thế nào?
Khi hai selector cùng origin, cùng layer và cùng importance nhưng một selector có ID còn selector kia có nhiều class, bạn sẽ tính specificity và xác định bên thắng ra sao?
Bạn sẽ phân biệt specificity của :where(), :is(), :not() và :has() khi viết các selector phức hợp mà vẫn muốn kiểm soát khả năng ghi đè như thế nào?
Một selector dùng :where(.card, #featured) rồi quy tắc khác dùng .card, bạn sẽ giải thích vì sao độ ưu tiên khác kỳ vọng của người chỉ đếm ID trong selector như thế nào?
Khi dùng :has() để chọn phần tử cha dựa vào con hoặc anh em, bạn sẽ xác định phạm vi điều kiện và tác động khi cấu trúc DOM thay đổi như thế nào?
Một style áp dụng bằng selector .nav a nhưng bị quy tắc a:focus-visible ghi đè bất ngờ, bạn sẽ phân tích specificity, thứ tự khai báo và cascade layer bằng DevTools ra sao?
Khi selector :nth-child() và :nth-of-type() cho kết quả khác nhau trong danh sách trộn nhiều loại phần tử, bạn sẽ giải thích cách mỗi pseudo-class đếm phần tử như thế nào?
Một danh sách được lọc bằng JavaScript khiến thứ tự các phần tử trong DOM thay đổi, bạn sẽ đánh giá độ bền của selector dựa trên vị trí với selector dựa vào class trạng thái ra sao?
Bạn sẽ phân biệt descendant combinator, child combinator và adjacent/general sibling combinators để tránh CSS vô tình tác động tới cấu trúc lồng sâu ra sao?
Khi một biểu mẫu có nhiều checkbox và radio, bạn sẽ dùng :checked, :disabled, :required và :invalid như thế nào mà không dùng CSS thay cho validation nghiệp vụ?
Một trang đang dùng :focus để hiển thị outline nhưng muốn tôn trọng cách tương tác bàn phím với chuột, bạn sẽ quyết định vai trò của :focus-visible như thế nào?
Khi người dùng tab vào thành phần con của một hộp, bạn sẽ so sánh :focus-within với :focus trong việc làm nổi bật nhóm trường của form ra sao?
Một thư viện component muốn cho phép consumer tùy biến mà không tạo cuộc đua specificity, bạn sẽ lựa chọn class API, custom properties và cascade layers như thế nào?
Khi một phần tử nhận color từ cha nhưng không nhận border hoặc margin, bạn sẽ giải thích sự khác biệt giữa inherited và non-inherited properties ra sao?
Bạn sẽ phân biệt các keyword inherit, initial, unset, revert và revert-layer khi cần hoàn nguyên style của một phần tử trong hệ thống nhiều lớp CSS như thế nào?
Một reset dùng all: unset trên nút bấm làm mất kiểu hiển thị và trạng thái focus mong đợi, bạn sẽ đánh giá tác dụng phụ và phương án reset chọn lọc ra sao?
Khi một custom property --brand-color được khai báo trên :root và ghi đè ở một container, bạn sẽ mô tả cơ chế cascade và inheritance của biến đó như thế nào?
Một declaration dùng var(--gap, 1rem) nhưng --gap tồn tại với giá trị không hợp lệ cho property đích, bạn sẽ giải thích thời điểm kiểm tra giá trị và hành vi fallback như thế nào?
Bạn sẽ phân biệt custom property không đăng ký với property được khai báo bằng @property về syntax validation, inherits và initial-value ra sao?
Một design system dùng custom property để truyền màu và spacing xuống shadow tree, bạn sẽ giải thích giới hạn của selector xuyên Shadow DOM và đường truyền biến CSS như thế nào?
Khi một component sử dụng ::part() để cho phép style phần tử bên trong Shadow DOM, bạn sẽ phân biệt cơ chế này với class selector thông thường như thế nào?
Bạn sẽ giải thích :host và :host-context() có vai trò gì trong stylesheet của Web Component và cách phụ thuộc theme bên ngoài có thể gây coupling ra sao?
Một trang có nhiều quy tắc @media, @supports và @container cùng áp dụng, bạn sẽ truy vết declaration cuối cùng và điều kiện môi trường của từng quy tắc như thế nào?
Khi browser không hỗ trợ một CSS property mới, bạn sẽ thiết kế progressive enhancement bằng fallback declarations hoặc @supports sao cho giao diện vẫn dùng được ra sao?
Một selector sử dụng namespace hoặc escape ký tự đặc biệt trong tên class được sinh từ dữ liệu, bạn sẽ phân biệt cú pháp CSS hợp lệ với giá trị attribute selector như thế nào?
Khi class name chứa dấu hai chấm hoặc ký tự có ý nghĩa cú pháp, bạn sẽ xác định cách escape selector và giảm phụ thuộc vào tên động trong ứng dụng như thế nào?
Một bảng CSS chứa các rule lặp và ghi đè nhiều lần, bạn sẽ dùng bảng Computed Styles và matched rules trong DevTools để tìm nguồn gây xung đột ra sao?
Khi một property bị gạch bỏ trong DevTools, bạn sẽ kiểm tra lần lượt điều kiện selector, cascade origin, layer, specificity và thứ tự nguồn như thế nào?
Một nhóm định tăng specificity bằng cách lặp class nhiều lần để sửa nhanh lỗi giao diện, bạn sẽ phân tích chi phí bảo trì và cách thiết kế lại kiến trúc cascade như thế nào?
Khi cùng một selector được định nghĩa trong stylesheet tải trước và sau nhưng giá trị không như mong đợi, bạn sẽ tìm tác động của import, layer, importance và shorthand ra sao?
Một shorthand như background hoặc border ghi đè longhand khai báo trước đó, bạn sẽ kiểm tra cơ chế reset các thành phần không được ghi rõ như thế nào?
Bạn sẽ phân biệt pseudo-element ::before, ::after và phần tử DOM thật về khả năng chứa nội dung có ý nghĩa, hỗ trợ tiếp cận và hiệu ứng bố cục như thế nào?
Khi một thành phần cần nhận style theo ngôn ngữ hoặc chiều viết của nội dung, bạn sẽ kết hợp :lang(), :dir() và logical properties như thế nào?
Một giao diện có phần tử vừa mang trạng thái active, disabled và selected, bạn sẽ xây quy tắc ưu tiên các trạng thái trong CSS để tránh style mâu thuẫn ra sao?
Một card khai báo width: 300px nhưng xuất hiện rộng hơn vì padding và border, bạn sẽ dùng mô hình hộp để giải thích kích thước thực tế và vai trò của box-sizing ra sao?
Khi toàn bộ ứng dụng áp dụng box-sizing: border-box nhưng một widget bên thứ ba hiển thị sai, bạn sẽ xác định quy tắc reset kế thừa hay ghi đè đã ảnh hưởng đến nó như thế nào?
Hai phần tử block kề nhau có margin dọc, vì sao tổng khoảng cách đôi khi không bằng tổng hai margin và bạn sẽ chẩn đoán margin collapsing ra sao?
Khi margin-top của phần tử con có vẻ đẩy cả container cha xuống, bạn sẽ xác định điều kiện margin collapsing và cách tạo ranh giới bố cục thích hợp ra sao?
Một phần tử có overflow: hidden được dùng để tránh margin collapse nhưng làm cắt dropdown, bạn sẽ chọn phương án thay thế nào để xử lý đúng cả hai yêu cầu?
Bạn sẽ phân biệt normal flow, block formatting context và stacking context để giải thích vì sao một phần tử tạo bố cục riêng nhưng chưa chắc tạo lớp xếp chồng như thế nào?
Khi phần tử float làm nội dung chữ bao quanh nhưng container cha không tự bao chiều cao như mong đợi, bạn sẽ chọn clear, flow-root hoặc layout hiện đại như thế nào?
Một component dùng display: contents khiến box wrapper biến mất khỏi bố cục, bạn sẽ kiểm tra tác động tới semantics, accessibility tree và khả năng style wrapper ra sao?
Bạn sẽ so sánh display: none, visibility: hidden, opacity: 0 và content-visibility trong việc chiếm chỗ, nhận tương tác, accessibility và chi phí render như thế nào?
Khi một phần tử width: 100% cộng thêm padding làm trang cuộn ngang, bạn sẽ lần theo containing block, box-sizing và sizing constraints để xử lý ra sao?
Một ảnh có width: 100% nhưng chiều cao không giữ tỷ lệ khi container thay đổi, bạn sẽ dùng height: auto, aspect-ratio hoặc object-fit theo yêu cầu nào?
Khi container áp aspect-ratio mà cả width và height đều được đặt cố định, bạn sẽ giải thích khi nào tỷ lệ ưu tiên và khi nào kích thước cố định quyết định box ra sao?
Bạn sẽ phân biệt min-content, max-content và fit-content khi trình duyệt tính preferred size của nội dung dài không có khoảng trắng như thế nào?
Một đoạn text dài làm cột bố cục vượt bề rộng thiết bị, bạn sẽ kiểm tra min-width: auto, overflow-wrap và min-width: 0 trước khi thay đổi bố cục ra sao?
Khi một phần tử dùng width: min(100%, 60rem), bạn sẽ giải thích trình duyệt chọn kích thước qua hàm min và điều gì xảy ra nếu parent có kích thước không xác định ra sao?
Một component dùng clamp() cho chiều rộng hoặc spacing, bạn sẽ chọn giá trị tối thiểu, ưu tiên và tối đa để tránh kích thước quá nhỏ hoặc quá lớn như thế nào?
Khi một phần tử absolute positioned bị đặt sai vị trí, bạn sẽ truy tìm containing block hình thành từ position, transform hoặc các property liên quan như thế nào?
Một badge đặt position: absolute bên trong card không nằm theo card, bạn sẽ giải thích điều kiện để card trở thành containing block và cách xử lý ra sao?
Bạn sẽ so sánh position: relative, absolute, fixed và sticky theo việc tham gia normal flow, mốc tham chiếu và tương tác với cuộn trang như thế nào?
Một header position: sticky không hoạt động trong bố cục lồng nhiều container, bạn sẽ kiểm tra scroll container, inset và kích thước giới hạn như thế nào?
Khi phần tử fixed xuất hiện bám theo một ancestor thay vì viewport, bạn sẽ phân tích ảnh hưởng của transform hoặc thuộc tính tạo containing block trên ancestor ra sao?
Một menu z-index: 9999 vẫn nằm dưới overlay có z-index nhỏ hơn, bạn sẽ dùng khái niệm stacking context để truy vết thứ bậc thực tế ra sao?
Khi transform hoặc opacity làm một phần tử tạo stacking context mới, bạn sẽ giải thích vì sao z-index của hậu duệ không thể vượt qua stacking context của cha như thế nào?
Một modal được đưa vào top layer qua dialog nhưng dropdown thường vẫn bị chặn, bạn sẽ so sánh top layer với thứ tự z-index bình thường và xác định cách mở overlay phù hợp ra sao?
Khi popover cần neo vào nút ở vị trí sát mép viewport, bạn sẽ cân nhắc anchor positioning, collision handling và fallback trên browser chưa hỗ trợ như thế nào?
Một danh sách dùng overflow: auto cho vùng cuộn nhưng popup bị cắt ở rìa, bạn sẽ phân biệt clipping, stacking context và portal sang lớp khác như thế nào?
Khi dùng overflow-x: hidden và overflow-y: visible trên cùng element mà kết quả không đúng kỳ vọng, bạn sẽ giải thích quy tắc computed values của overflow như thế nào?
Một layout có thanh cuộn xuất hiện làm nội dung nhảy ngang, bạn sẽ đánh giá scrollbar-gutter, độ rộng container và trải nghiệm trên các hệ điều hành ra sao?
Một thành phần đặt height: 100vh trên điện thoại bị che bởi thanh địa chỉ trình duyệt, bạn sẽ lựa chọn dvh, svh, lvh và fallback ra sao?
Bạn sẽ phân biệt em, rem, px, %, vw và các viewport unit động trong bối cảnh typography, spacing và mức zoom của người dùng như thế nào?
Khi line-height được đặt bằng số không có đơn vị ở container, bạn sẽ giải thích cách giá trị này kế thừa và tính trên kích thước chữ của phần tử con như thế nào?
Một thẻ button dùng padding lớn nhưng focus ring bị cắt do overflow của ancestor, bạn sẽ điều chỉnh vùng clipping và cách biểu diễn focus để không mất khả năng truy cập ra sao?
Khi nội dung RTL được đưa vào giao diện vốn dùng margin-left và padding-right, bạn sẽ chuyển sang logical properties để hỗ trợ nhiều chiều viết như thế nào?
Một component có inset-inline-start và margin-block-end, bạn sẽ giải thích tương quan với writing-mode và direction khi đổi từ tiếng Anh sang ngôn ngữ viết dọc như thế nào?
Khi một inline element chứa nội dung nhiều dòng, bạn sẽ phân tích line boxes, vertical-align và cách background, padding hoặc border hiển thị theo các dòng ra sao?
Một tooltip dùng pointer-events: none để click xuyên qua nhưng vẫn xuất hiện trên tab keyboard, bạn sẽ phân biệt pointer hit-testing với focus và semantics như thế nào?
Khi thay đổi display một phần tử từ block sang inline-flex, bạn sẽ giải thích điều gì thay đổi với formatting context bên trong và cách box tham gia flow bên ngoài ra sao?
Một container có min-height nhưng nội dung bị overflow khi người dùng phóng chữ lớn, bạn sẽ thiết kế chiều cao linh hoạt và tránh khóa cứng bố cục như thế nào?
Khi dùng contain: layout hoặc contain: size để cô lập component, bạn sẽ đánh giá tác động tới intrinsic sizing, containing block và phần tử định vị như thế nào?
Một giao diện có shadow dày và border đặt sát viewport, bạn sẽ phân biệt vùng tạo layout với vùng vẽ ngoài border để tránh cắt hiệu ứng ra sao?
Một thanh điều hướng Flexbox có logo, menu và nút đăng nhập, bạn sẽ xác định flex container, main axis và cross axis để dàn hàng và căn chỉnh trên nhiều kích thước màn hình như thế nào?
Khi flex-direction chuyển từ row sang column, bạn sẽ giải thích vì sao justify-content và align-items tác động lên những trục khác nhau so với trước ra sao?
Một flex item có nội dung rất dài làm đẩy sidebar khỏi viewport, bạn sẽ kiểm tra min-width: auto, flex-basis và min-width: 0 để xử lý như thế nào?
Bạn sẽ so sánh flex: 1 với flex: auto và flex: 0 1 auto về basis, grow, shrink khi các item có nội dung dài ngắn khác nhau như thế nào?
Khi ba item cùng flex-grow: 1 nhưng chiều rộng cuối cùng không bằng nhau, bạn sẽ phân tích kích thước cơ sở, không gian còn lại và quy tắc phân bổ ra sao?
Một hàng thẻ sản phẩm phải co hẹp mà không làm nội dung vỡ, bạn sẽ đánh giá flex-shrink, min-width và overflow của từng item như thế nào?
Khi đặt gap trên flex container thay vì margin trên từng item, bạn sẽ so sánh hành vi khi flex-wrap tạo nhiều dòng và cách tránh khoảng trống ngoài mép ra sao?
Một flex container có nhiều dòng sau wrap, bạn sẽ phân biệt align-content và align-items khi căn từng dòng và từng item trong vùng có chiều cao xác định ra sao?
Một trang đổi thứ tự trực quan các thẻ bằng order trong Flexbox nhưng keyboard tab theo thứ tự cũ, bạn sẽ giải thích rủi ro accessibility và cách sắp DOM như thế nào?
Khi một item dùng margin-inline-start: auto trong hàng Flexbox, bạn sẽ phân tích cách auto margin hấp thụ free space so với justify-content ra sao?
Một button bị kéo cao bằng chiều cao item khác trong flex row, bạn sẽ xác định align-items: stretch và điều kiện kích thước cross-size để xử lý thế nào?
Khi một layout desktop dùng flex row và mobile dùng flex column, bạn sẽ lựa chọn breakpoint theo dữ liệu nội dung thay vì chỉ theo tên thiết bị như thế nào?
Một lưới dashboard cần cột sidebar cố định và vùng nội dung linh hoạt, bạn sẽ xây grid-template-columns với minmax() và kiểm soát tràn nội dung ra sao?
Khi dùng repeat(auto-fit, minmax(...)) và repeat(auto-fill, minmax(...)), bạn sẽ giải thích khác biệt về track rỗng và cách card lấp không gian như thế nào?
Một Grid item được đặt bằng grid-column: span 2 nhưng không đủ chỗ ở cuối hàng, bạn sẽ phân tích auto-placement và ảnh hưởng của dense packing như thế nào?
Khi dùng grid-auto-flow: dense để lấp khoảng trống, bạn sẽ đánh giá sự khác biệt giữa thứ tự trực quan và thứ tự DOM đối với đọc màn hình, bàn phím ra sao?
Một layout có các vùng header, sidebar, main và footer, bạn sẽ chọn grid-template-areas để làm rõ cấu trúc và tránh đặt tên vùng không chữ nhật như thế nào?
Khi nội dung trong cột Grid khiến track 1fr vượt quá vùng chứa, bạn sẽ so sánh 1fr với minmax(0, 1fr) và quy tắc min-content contribution ra sao?
Một bảng dữ liệu dùng CSS Grid nhưng hàng bên trong không thẳng cột vì mỗi hàng là grid riêng, bạn sẽ cân nhắc shared grid hoặc subgrid như thế nào?
Bạn sẽ dùng subgrid để đồng bộ các cột giữa thẻ cha và các thành phần con thế nào, đồng thời dự kiến fallback cho môi trường chưa hỗ trợ ra sao?
Một dashboard có nhiều track implicit do item được đặt ngoài explicit grid, bạn sẽ giải thích grid-auto-columns, grid-auto-rows và tác động tới kích thước bố cục thế nào?
Khi grid gap và phần trăm width cùng được khai báo, bạn sẽ kiểm tra vì sao tổng chiều rộng có thể vượt container và cách dùng track sizing thích hợp ra sao?
Một layout cần một vùng nội dung giới hạn 72rem nhưng vẫn có gutter thay đổi theo màn hình, bạn sẽ thiết kế wrapper với min(), max() hoặc clamp() như thế nào?
Khi một card phải đổi từ bố cục hai cột sang một cột dựa trên không gian thực nhận, bạn sẽ ưu tiên container query hay media query và vì sao?
Một component dùng container-type: inline-size nhưng truy vấn không kích hoạt, bạn sẽ kiểm tra query container gần nhất, tên container và kích thước nội tuyến ra sao?
Khi nhiều ancestor đều có container-type và container-name, bạn sẽ giải thích cách @container chọn ancestor phù hợp và nguy cơ truy vấn nhầm vùng chứa như thế nào?
Một component muốn đổi layout theo chiều rộng container nhưng chiều cao vẫn phụ thuộc nội dung, bạn sẽ chọn inline-size containment thay vì size containment như thế nào?
Bạn sẽ so sánh container query units như cqw với viewport units như vw khi xây typography và spacing cho component dùng lại ở nhiều khu vực như thế nào?
Khi dùng container query kích hoạt thay đổi kích thước chính container, bạn sẽ kiểm tra vòng phụ thuộc và cơ chế containment nhằm tránh layout không ổn định ra sao?
Một trang có sidebar mở và đóng làm vùng nội dung thay đổi, bạn sẽ giải thích vì sao component card dùng container queries có thể phù hợp hơn các breakpoint viewport như thế nào?
Khi CSS hỗ trợ style queries ở một số browser nhưng không đồng đều, bạn sẽ lên kế hoạch progressive enhancement để không làm mất nội dung cơ bản ra sao?
Một media query chỉ dựa vào max-width bị lỗi ở chế độ cửa sổ chia đôi và khi zoom lớn, bạn sẽ thiết kế responsive breakpoint theo khả năng bố cục thực tế như thế nào?
Khi ứng dụng cần thích ứng cả orientation, pointer coarse và hover, bạn sẽ kết hợp media features theo khả năng thiết bị mà không suy diễn loại thiết bị ra sao?
Một giao diện cần tránh đặt hành động quan trọng chỉ ở trạng thái hover, bạn sẽ kiểm tra tương tác trên touch, keyboard và thiết bị hỗ trợ bút như thế nào?
Bạn sẽ xây chiến lược mobile-first với min-width media queries ra sao để giảm ghi đè và vẫn hỗ trợ desktop có cửa sổ hẹp như thế nào?
Một hero image cần giữ điểm nhấn khi tỷ lệ khung thay đổi, bạn sẽ điều chỉnh object-fit và object-position cùng kích thước container như thế nào?
Một card image dùng aspect-ratio cố định nhưng nội dung văn bản dưới ảnh thay đổi nhiều theo ngôn ngữ, bạn sẽ tách trách nhiệm kích thước ảnh khỏi chiều cao card thế nào?
Một trang kết hợp flex cho thanh điều hướng và grid cho nội dung chính, bạn sẽ xác định ranh giới bố cục nào tránh lồng nhiều container không cần thiết ra sao?
Khi người dùng tăng cỡ chữ tới 200% khiến item trên một hàng bị chèn ép, bạn sẽ điều chỉnh wrapping, min-size và breakpoint để nội dung không bị che ra sao?
Một layout có element sticky nằm trong grid item rất thấp, bạn sẽ phân tích vì sao vùng cuộn của sticky không đủ và điều chỉnh alignment hoặc độ cao như thế nào?
Một trang dùng font web khiến văn bản nhảy bố cục khi font tải xong, bạn sẽ lựa chọn font-display và fallback metrics để giảm thay đổi kích thước như thế nào?
Khi cần chọn một font stack hỗ trợ tiếng Việt, ký tự Latin mở rộng và emoji, bạn sẽ kiểm tra glyph coverage, fallback và sự nhất quán chiều cao dòng ra sao?
Một giao diện đặt font-size theo vw làm chữ quá nhỏ trên điện thoại và quá lớn trên màn hình rộng, bạn sẽ thiết kế fluid type với clamp() như thế nào?
Khi user thay đổi kích thước chữ mặc định trong browser, bạn sẽ giải thích lợi ích của rem cho typography và giới hạn khi dùng px cố định trên mọi thành phần ra sao?
Một đoạn tiêu đề cần ngắt dòng hợp lý theo kích thước vùng chứa, bạn sẽ cân nhắc text-wrap: balance, max-width và fallback cho browser như thế nào?
Bạn sẽ so sánh line-height bằng hệ số không đơn vị với line-height theo px khi các thành phần con có cỡ chữ và kiểu chữ khác nhau như thế nào?
Một bảng có cột chữ dài không ngắt dòng làm tràn container, bạn sẽ chọn overflow-wrap, word-break và hyphens theo ngôn ngữ nội dung như thế nào?
Khi người dùng sao chép text từ trang, bạn sẽ đánh giá hậu quả của việc dùng CSS generated content để đặt thông tin quan trọng thay vì dùng nội dung HTML ra sao?
Một giao diện sử dụng text-transform: uppercase cho nhãn có nhiều ngôn ngữ, bạn sẽ kiểm tra quy tắc viết hoa theo locale, font metrics và khả năng đọc như thế nào?
Một đoạn văn dùng text-overflow: ellipsis nhưng dấu ba chấm không xuất hiện, bạn sẽ kiểm tra overflow, white-space và kích thước vùng chứa như thế nào?
Khi cần giới hạn mô tả sản phẩm trong nhiều dòng, bạn sẽ so sánh line-clamp với việc cắt dữ liệu thực tế và kiểm tra khả năng tiếp cận nội dung đầy đủ ra sao?
Một thiết kế muốn căn số liệu tài chính theo cột nhưng các chữ số có chiều rộng khác nhau, bạn sẽ dùng font-variant-numeric và kiểm tra font support như thế nào?
Một nút có icon SVG và chữ bị lệch baseline, bạn sẽ phân tích inline formatting, vertical-align và việc dùng flex alignment để căn chính xác như thế nào?
Khi dùng CSS color dạng hex, rgb(), hsl() và oklch(), bạn sẽ giải thích khác biệt về không gian màu, khả năng nội suy và lựa chọn cho design tokens ra sao?
Một thiết kế dùng color-mix() để tạo màu tương tác từ màu nền, bạn sẽ kiểm tra không gian pha màu, tương phản và fallback khi không hỗ trợ như thế nào?
Khi hai màu trông đủ khác biệt trên màn hình thiết kế nhưng chữ nhỏ khó đọc, bạn sẽ đo contrast ratio và kiểm tra độ tương phản trong trạng thái hover, focus, disabled ra sao?
Một trang hỗ trợ dark mode qua prefers-color-scheme, bạn sẽ thiết kế biến màu, color-scheme và khả năng người dùng ghi đè lựa chọn hệ thống như thế nào?
Khi khai báo color-scheme: light dark mà không chỉnh toàn bộ palette ứng dụng, bạn sẽ giải thích ảnh hưởng lên các control gốc của browser và vùng thiếu đồng bộ ra sao?
Một biểu đồ phân loại nhóm chỉ bằng màu đỏ và xanh lá, bạn sẽ chỉnh CSS và ký hiệu bổ sung thế nào để người dùng khó phân biệt màu vẫn hiểu dữ liệu ra sao?
Khi sử dụng currentColor trong SVG icon và border, bạn sẽ giải thích cách giá trị màu kế thừa giúp icon đồng bộ với trạng thái văn bản như thế nào?
Một giao diện sử dụng gradient làm nền cho text màu trắng, bạn sẽ kiểm tra các điểm có tương phản thấp trên toàn vùng gradient thay vì chỉ kiểm tra một màu như thế nào?
Khi user bật forced-colors mode, bạn sẽ kiểm tra CSS màu tùy biến và quyết định khi nào dùng system colors hoặc forced-color-adjust ra sao?
Một component có trạng thái thành công và lỗi chỉ thể hiện bằng màu nền, bạn sẽ thiết kế thêm text, icon và semantics để không phụ thuộc riêng vào màu như thế nào?
Khi animate chiều cao của accordion bằng height và gây giật trên danh sách dài, bạn sẽ phân tích layout cost và các phương án chuyển động phù hợp như thế nào?
Bạn sẽ phân biệt transition với keyframes animation về trigger, trạng thái đầu-cuối, số lần lặp và cách kiểm soát kết thúc chuyển động như thế nào?
Một menu chuyển động bằng transform: translateX thay vì left, bạn sẽ đánh giá khả năng compositor xử lý, layout shift và điều kiện cần profiling như thế nào?
Khi hover transition được đặt trên một nút có trạng thái focus và active khác nhau, bạn sẽ đảm bảo chuyển động giữa các trạng thái không làm mất dấu hiệu tương tác như thế nào?
Một trang có parallax scrolling gây khó chịu cho người nhạy cảm chuyển động, bạn sẽ áp dụng prefers-reduced-motion và thiết kế phương án giảm chuyển động như thế nào?
Khi người dùng bật reduced motion, bạn sẽ phân biệt việc tắt chuyển động trang trí với giữ lại tín hiệu trạng thái thiết yếu để UI vẫn dễ hiểu như thế nào?
Một skeleton loading có animation liên tục trên nhiều card, bạn sẽ cân nhắc hiệu năng, ưu tiên motion và ảnh hưởng tới người dùng sử dụng thiết bị yếu ra sao?
Khi animation bị lặp vô hạn, bạn sẽ xác định tình huống cần pause, stop hoặc hide control cho người dùng và vai trò của CSS so với logic ứng dụng như thế nào?
Một thành phần dùng animation-fill-mode và animation-delay để hiện nội dung, bạn sẽ đảm bảo nội dung vẫn khả dụng nếu animation không chạy hoặc người dùng tắt CSS như thế nào?
Khi người dùng dùng bàn phím để di chuyển giữa các control, bạn sẽ đánh giá độ rõ của focus indicator, khoảng cách và việc outline bị che bởi overflow như thế nào?
Một thiết kế dùng outline: none để bỏ viền mặc định nhưng không có style thay thế, bạn sẽ giải thích ảnh hưởng tới keyboard accessibility và cách sửa như thế nào?
Khi kích thước vùng bấm thực tế của icon button nhỏ hơn hình ảnh cảm nhận, bạn sẽ tăng target size bằng padding, min-size và kiểm tra không chồng hit area ra sao?
Một tooltip chỉ xuất hiện khi hover, bạn sẽ thiết kế hành vi tương đương cho focus và touch, đồng thời đảm bảo người dùng có thể đọc nội dung tooltip như thế nào?
Một form hiển thị lỗi bằng :invalid nhưng không có mô tả trường lỗi, bạn sẽ giải thích vai trò của CSS state so với label, ARIA và validation messages như thế nào?
Khi đặt CSS order khác thứ tự DOM trong giao diện thẻ, bạn sẽ đánh giá ảnh hưởng tới reading order, focus order và cách thiết kế lại content order như thế nào?
Một trang trông tốt ở mức zoom 100% nhưng mất nút hành động khi zoom 400%, bạn sẽ tổ chức kiểm thử reflow, giới hạn chiều rộng và nội dung overflow ra sao?
Khi dùng pseudo-element để vẽ icon thông báo quan trọng, bạn sẽ xác định nội dung nào phải xuất hiện trong DOM để công nghệ hỗ trợ vẫn nhận được ý nghĩa như thế nào?
Một trang hóa đơn in ra bị mất màu nền và có thanh điều hướng không cần thiết, bạn sẽ thiết kế @media print và kiểm tra print preview trên nhiều trình duyệt như thế nào?
Khi in một bảng dài nhiều trang, bạn sẽ xử lý page breaks, tiêu đề bảng lặp lại và tránh cắt hàng dữ liệu quan trọng như thế nào?
Một báo cáo cần khổ giấy A4 với lề xác định, bạn sẽ lựa chọn @page size và margin như thế nào, đồng thời hiểu giới hạn do trình duyệt và thiết lập máy in ra sao?
Một sơ đồ dùng màu nền để thể hiện trạng thái nhưng bản in trắng đen làm mất ý nghĩa, bạn sẽ xây chiến lược màu và ký hiệu cho print stylesheet như thế nào?
Khi một trang có nút bấm, modal và nội dung động, bạn sẽ xác định phần tử nào cần ẩn hoặc mở rộng khi in để không mất dữ liệu quan trọng ra sao?
Một tài liệu dài có heading bị tách khỏi đoạn văn đi kèm giữa hai trang in, bạn sẽ sử dụng break-before, break-after và break-inside thích hợp như thế nào?
Một layout Grid hai cột hiển thị tốt trên màn hình nhưng bản in bị thu nhỏ khó đọc, bạn sẽ thiết kế lại luồng một cột hoặc giới hạn width cho media print ra sao?
Khi các link trong tài liệu in không còn có khả năng click, bạn sẽ quyết định cách hiển thị URL đích hoặc thông tin tham chiếu mà không làm rối nội dung như thế nào?
Một trang in có nội dung dài bị che bởi header position: fixed, bạn sẽ kiểm tra hành vi print của fixed/sticky và thay đổi bố cục cho bản in như thế nào?
Khi in một bảng có nhiều cột vượt bề ngang trang giấy, bạn sẽ cân nhắc đổi hướng trang, kích thước chữ, bỏ cột phụ và khả năng đọc sau in ra sao?
Một ứng dụng cần in hóa đơn từ browser nhưng người dùng chỉnh scale của hộp thoại print, bạn sẽ phân biệt phần CSS kiểm soát được với tùy chọn do trình duyệt quyết định như thế nào?
Một số browser không in background images mặc định, bạn sẽ lựa chọn fallback, tính cần thiết của hình ảnh và cách kiểm thử print-color-adjust ra sao?
Một website đặt width theo viewport và các viewport unit được dùng trong @media print, bạn sẽ đánh giá điều gì xảy ra khi vùng in có kích thước khác màn hình như thế nào?
Một form đã nhập dữ liệu hiển thị placeholder thay cho label, bạn sẽ đánh giá tính đủ thông tin khi in và khả năng dùng tài liệu sau khi rời màn hình ra sao?
Khi muốn đo thời gian một chuyển đổi giao diện, bạn sẽ tách CSS style calculation, layout, paint và compositing trong Performance panel như thế nào?
Một animation dùng top và left liên tục khiến frame rate giảm, bạn sẽ đo số lần layout và cân nhắc transform để giảm chi phí như thế nào?
Khi animation transform trông mượt nhưng chữ có vẻ mờ trên một số thiết bị, bạn sẽ đánh giá trade-off về rasterization, pixel alignment và chất lượng hiển thị ra sao?
Một component dùng will-change: transform trên hàng nghìn item, bạn sẽ giải thích vì sao tăng layer có thể tốn bộ nhớ và cách giới hạn will-change ra sao?
Một trang rất dài chứa nhiều mục ngoài viewport, bạn sẽ xem xét content-visibility: auto và contain-intrinsic-size để giảm render cost mà hạn chế layout shift như thế nào?
Bạn sẽ so sánh contain: paint với overflow clipping và ảnh hưởng tới hiệu ứng đổ bóng, popup hoặc phần tử con vượt ranh giới như thế nào?
Một ứng dụng có hàng chục nghìn DOM nodes và tương tác chậm, bạn sẽ phân biệt chi phí style recalculation, layout, paint và nhu cầu virtualize nội dung như thế nào?
Khi một style thay đổi class trên phần tử cha và khiến nhiều hậu duệ phải tính lại style, bạn sẽ tìm phạm vi invalidation qua DevTools và tối ưu cấu trúc selector ra sao?
Một bộ chọn có nhiều quan hệ hậu duệ và :has() phức tạp được sử dụng trên danh sách dài, bạn sẽ đo style calculation thực tế trước khi thay đổi selector như thế nào?
Khi một trang bị layout thrashing do JavaScript đọc offsetWidth xen kẽ ghi style, bạn sẽ giải thích mối quan hệ giữa CSS layout và trình tự đọc/ghi DOM ra sao?
Một ảnh tải muộn làm card nhảy chiều cao, bạn sẽ dùng width/height, aspect-ratio và placeholder để giữ layout ổn định và cải thiện CLS như thế nào?
Một font tải muộn làm heading thay đổi kích thước, bạn sẽ phân tích mối quan hệ giữa font-display, fallback metrics và chỉ số layout stability ra sao?
Khi phát triển responsive image, bạn sẽ phân biệt CSS sizing với srcset/sizes của HTML để trình duyệt tải asset đúng kích thước ra sao?
Một trang dùng background image có độ phân giải rất lớn cho tất cả viewport, bạn sẽ tối ưu asset và lựa chọn image-set hoặc media conditions như thế nào?
Khi hiệu năng rendering giảm trong lúc người dùng cuộn, bạn sẽ đo main-thread work, compositor activity và yếu tố sticky, shadows, filters, backdrop-filter như thế nào?
Một modal dùng backdrop-filter trên vùng phủ toàn màn hình và gặp giật khi animate, bạn sẽ phân tích chi phí compositing và thiết kế fallback hiệu năng thấp ra sao?
Khi một CSS transition dùng filter và box-shadow trên nhiều card cùng lúc, bạn sẽ so sánh chi phí paint với thay đổi opacity hoặc transform như thế nào?
Một trang tải nhiều stylesheet chặn render trước khi hiển thị nội dung đầu, bạn sẽ tìm critical CSS, tải không cần thiết và quan hệ phụ thuộc stylesheet như thế nào?
Khi dùng @import bên trong CSS file so với link stylesheet trong HTML, bạn sẽ đánh giá thứ tự tải và waterfall network ảnh hưởng thời gian render như thế nào?
Một ứng dụng đa theme có nhiều CSS rules không sử dụng, bạn sẽ dùng coverage tools và phân tích runtime states trước khi xóa để tránh làm hỏng màn hình hiếm dùng ra sao?
Khi một component render tốt trong Chrome nhưng khác Safari hoặc Firefox, bạn sẽ xây ma trận kiểm thử tính năng CSS, fallback và phương pháp kiểm tra browser support như thế nào?
Một trang có CSS minification nhưng layout vẫn chậm, bạn sẽ giải thích vì sao kích thước file tải nhỏ không đồng nghĩa với chi phí style/layout thấp ra sao?
Khi thiết kế CSS architecture cho ứng dụng lớn, bạn sẽ cân nhắc CSS Modules, utility classes, BEM và cascade layers trong việc tránh xung đột và tăng khả năng bảo trì như thế nào?
Một nhóm muốn đưa CSS-in-JS runtime vào ứng dụng mà first render đang chậm, bạn sẽ đánh giá chi phí tạo style, injection và lựa chọn build-time styles ra sao?
Bạn sẽ xây quy trình regression testing giao diện gồm nhiều viewport, zoom, màu hệ thống, reduced motion và print layout mà không chỉ dựa vào screenshot mặc định như thế nào?
Khi nhận báo cáo nút bị che trên điện thoại cụ thể, bạn sẽ tái hiện từ viewport, safe-area insets, dynamic viewport units đến scroll container và stacking contexts như thế nào?
Một giao diện có hệ thống design tokens cho màu, spacing và typography, bạn sẽ thiết kế custom properties, quy tắc đặt tên và kiểm thử fallback để dùng được qua nhiều component như thế nào?
