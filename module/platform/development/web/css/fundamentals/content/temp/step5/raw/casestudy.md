Một trang danh mục có bộ lọc, thẻ sản phẩm và nút yêu thích lồng nhau; bạn thiết kế bộ chọn CSS chỉ tô trạng thái hover của nút đang tương tác mà không làm thay đổi nút trong thẻ khác, rồi kiểm chứng bằng các thao tác chuột như thế nào?
Một bảng dữ liệu có các hàng lỗi được gắn thuộc tính data-state nhưng trạng thái thay đổi sau khi fetch; bạn chọn bộ chọn thuộc tính như thế nào để phản ánh trạng thái mà không phụ thuộc tên class được sinh động?
Một danh sách điều hướng gồm liên kết hiện tại và liên kết thường, nhưng cả hai dùng cùng class; bạn khai thác thuộc tính aria-current để tạo trạng thái hiện hành và kiểm tra không nhầm với hover như thế nào?
Một form có nhóm input tùy chọn và bắt buộc, khi dữ liệu thay đổi không được dựa trên vị trí phần tử; bạn thiết kế selector theo trạng thái valid/invalid và kiểm chứng lỗi hiển thị sau khi người dùng nhập như thế nào?
Một thẻ tin có tiêu đề, ảnh, mô tả và các nút, nhưng chỉ khi ảnh tồn tại mới cần khoảng cách riêng; bạn đánh giá sử dụng bộ chọn quan hệ :has và chiến lược dự phòng trên trình duyệt chưa hỗ trợ như thế nào?
Một bảng giá có các hàng được chèn động sau khi phân trang, bạn chọn selector để tạo sọc xen kẽ mà không thêm class thủ công và kiểm tra thứ tự sau khi lọc dữ liệu như thế nào?
Một vùng nội dung được nhúng từ bên thứ ba có các thẻ cùng tên với thành phần nội bộ; bạn giới hạn phạm vi selector để tránh làm hỏng style của nội dung khác như thế nào?
Một menu có nhiều cấp và phần tử con được sinh thêm, bạn viết quy tắc chỉ chọn con trực tiếp cho một cấp menu và kiểm chứng không áp dụng nhầm vào menu cấp ba như thế nào?
Một bảng điều khiển có nút thường, nút cảnh báo và nút đã vô hiệu hóa; bạn xây selector phân biệt trạng thái disabled thực tế với class mô phỏng và xác nhận hành vi focus như thế nào?
Một giao diện có nhóm tab nội bộ dùng radio input và label, bạn tận dụng trạng thái checked để đổi style của nhãn liên quan và kiểm tra quan hệ DOM khi thêm tab mới như thế nào?
Một khu vực thông báo có icon SVG lồng nhiều thành phần, bạn chọn selector theo lớp bao và trạng thái nội dung để thay màu hợp lý mà không phụ thuộc cấu trúc path của SVG ra sao?
Một form dùng cùng class cho checkbox, radio và text input, bạn áp dụng bộ chọn theo type để tránh thay đổi style của control không liên quan như thế nào?
Một danh sách có thẻ cuối không cần đường viền đáy, nhưng phần tử cuối có thể là một script hoặc node ẩn; bạn chọn bộ chọn cấu trúc và xác minh điều kiện cuối thực tế như thế nào?
Một thành phần hiển thị các đoạn văn có liên kết bất kỳ, yêu cầu chỉ đánh dấu đoạn chứa liên kết ngoài; bạn cân nhắc selector quan hệ và kiểm chứng selector không vô tình chọn liên kết nội bộ ra sao?
Một thư viện component có nhiều biến thể cùng markup và chỉ khác data-variant; bạn tạo selectors cho từng biến thể mà vẫn giữ quy tắc nền tái sử dụng và đo nguy cơ trùng ưu tiên như thế nào?
Một website có bộ chọn CSS sử dụng :not để loại trừ mục đang active, nhưng trạng thái active có thể đổi bằng JavaScript; bạn xác định bộ chọn và test cập nhật style tức thời như thế nào?
Một button từ thư viện giao diện bị CSS của trang sản phẩm ghi đè dù selector thư viện có vẻ cụ thể hơn; bạn truy dấu origin, cascade layer, specificity và thứ tự khai báo để tìm nguyên nhân như thế nào?
Một ứng dụng dùng @layer reset, base, components và utilities, nhưng utility không thắng khi component có !important; bạn tổ chức kiểm tra thứ tự layer của normal và important declarations như thế nào?
Một trang cũ có nhiều selector theo ID khiến nhóm phải thêm !important để sửa giao diện; bạn xây chiến lược giảm specificity mà không phá vỡ hành vi hiện hành như thế nào?
Một component có tiêu đề h2 kế thừa font-family từ body nhưng color bị style bên ngoài ghi đè; bạn dùng DevTools truy nguồn thuộc tính computed và phân biệt inheritance với cascade ra sao?
Một theme dùng CSS custom properties trên html rồi ghi đè trong vùng dashboard, nhưng popup được render ra ngoài vùng đó; bạn thiết kế vị trí cung cấp biến và kiểm thử phạm vi kế thừa như thế nào?
Một quy tắc dùng :where để tránh tăng specificity được đặt cạnh :is với các selector có độ ưu tiên khác nhau; bạn kiểm chứng mức ưu tiên thực tế khi có style xung đột như thế nào?
Một thư viện có stylesheet import vào một layer nhưng style nội bộ lại không ở layer, khiến quy tắc ghi đè bất ngờ; bạn phân tích vị trí quy tắc không layer và đề xuất cấu trúc cascade kiểm soát được như thế nào?
Một nút có thuộc tính style inline từ bên thứ ba trong khi sản phẩm cần đổi màu khi lỗi; bạn đánh giá giới hạn ghi đè inline style và phương án phối hợp API của thư viện như thế nào?
Một giao diện dùng CSS Modules và class hash nhưng vẫn có style toàn cục cho thẻ button; bạn thiết kế quy tắc scope và thứ tự layer để tránh rò rỉ giữa module như thế nào?
Một vùng nội dung có font-size 80% trên cha và rem trên con, nhưng thiết kế mong muốn cỡ chữ không bị thu nhỏ theo nesting; bạn xác định chỗ kế thừa, đơn vị và kiểm thử zoom như thế nào?
Một thẻ cảnh báo có custom property cho màu nền được đặt trong theme nhưng trong shadow tree của web component hiện màu khác; bạn theo dõi khả năng kế thừa biến và ranh giới Shadow DOM như thế nào?
Một sản phẩm cần hỗ trợ stylesheet riêng cho người dùng có độ tương phản cao, nhưng bản thiết kế dùng !important ở nhiều nơi; bạn đánh giá ưu tiên origin và thiết kế để sở thích người dùng không bị vô hiệu như thế nào?
Một bảng quản trị có kiểu chữ và spacing khác vùng công khai, trong khi cả hai dùng selector class tương tự; bạn phân chia cascade layers và root scope để ngăn hiệu ứng phụ như thế nào?
Một component cấp trên dùng color mặc định và cấp dưới dùng color: inherit, nhưng trong trạng thái disabled muốn đổi màu cục bộ; bạn xác minh thuộc tính nào kế thừa và khi nào cần override như thế nào?
Một stylesheet có nhiều !important nối tiếp nhưng bug chỉ xuất hiện sau khi import CSS của đối tác; bạn dùng cascade inspector và thứ tự nguồn để xây test hồi quy ưu tiên ra sao?
Một thiết kế đa thương hiệu lưu giá trị spacing qua biến CSS và style của theme chỉ thay biến; bạn xác định chiến lược fallback khi biến chưa được cung cấp và cách kiểm chứng theo từng brand như thế nào?
Một trang dùng scope riêng cho widget và muốn style tiêu đề h3 của widget mà không tác động tiêu đề cùng loại ở trang; bạn cân nhắc :scope, @scope và fallback trong ma trận trình duyệt như thế nào?
Một hệ thống đã có reset CSS toàn cục nhưng một plugin dùng all: revert khiến một phần UI khác hẳn; bạn phân tích revert và revert-layer trước khi chọn cách cô lập plugin ra sao?
Một card có width 320px, padding 24px và border 2px nhưng kích thước thực vượt thiết kế; bạn phân tích content-box và border-box rồi kiểm chứng tổng kích thước trong DevTools như thế nào?
Một trang mobile xuất hiện cuộn ngang chỉ khi có thanh thông báo dài, bạn truy tìm phần tử vượt viewport và chọn cơ chế wrap/overflow đúng thay vì ẩn toàn bộ lỗi như thế nào?
Một đoạn văn đặt margin-top bên trong section nhưng khoảng trống lại xuất hiện bên ngoài section; bạn phân tích hiện tượng margin collapsing và xác minh thay đổi khi tạo formatting context như thế nào?
Một khu vực ảnh đại diện phải giữ khung vuông khi ảnh nguồn có tỉ lệ ngang hoặc dọc, bạn chọn cơ chế aspect-ratio và object-fit phù hợp với việc không cắt nội dung quan trọng như thế nào?
Một modal có header và footer cố định trong hộp, còn nội dung giữa dài phải cuộn độc lập; bạn bố trí kích thước, overflow và min-size để tránh footer bị đẩy khỏi viewport như thế nào?
Một sidebar position: sticky không bám theo khi cuộn dù top đã đặt, bạn kiểm tra overflow của ancestor, chiều cao vùng chứa và điều kiện sticky như thế nào?
Một tooltip dùng position: absolute bị đặt lệch do ancestor có position khác dự kiến; bạn xác định containing block và chiến lược neo tooltip theo trigger như thế nào?
Một thanh công cụ position: fixed bị đặt trong vùng có transform khiến nó không bám viewport như mong đợi; bạn chẩn đoán containing block và phương án sửa DOM/CSS như thế nào?
Một dropdown có z-index rất lớn vẫn bị che bởi banner khác, bạn phân tích stacking context do transform, opacity hoặc isolation của ancestor rồi kiểm chứng như thế nào?
Một trang có footer xuất hiện giữa viewport khi nội dung ngắn, nhưng bị chồng lên nội dung khi trang dài; bạn thiết kế sticky footer bằng layout mà không dùng fixed và test hai tình huống ra sao?
Một ứng dụng nhúng biểu đồ SVG rộng trong cột nhỏ, cần cuộn riêng biểu đồ mà không gây tràn toàn trang; bạn chọn giới hạn width và overflow container như thế nào?
Một vùng danh sách có chiều cao giới hạn nhưng flex child không cuộn vì min-height mặc định, bạn xác định min-height và overflow thích hợp rồi kiểm tra trên thiết bị màn hình thấp ra sao?
Một trang nhiều section dùng scroll snap để chuyển phần nội dung, nhưng thanh tiêu đề sticky che mất tiêu đề section; bạn điều chỉnh snap và scroll offset mà không phá điều hướng bàn phím như thế nào?
Một card có box-shadow dày bị cắt trong container overflow hidden, bạn cân nhắc khoảng đệm, vùng clip và giới hạn scroll hợp lý để giữ hiệu ứng hiển thị như thế nào?
Một giao diện theo hướng viết từ phải sang trái có padding-left và margin-right cố định, khiến thứ tự bố cục sai; bạn chuyển sang logical properties và test cả hai writing direction như thế nào?
Một phần tử có max-width nhưng vẫn vượt màn hình khi padding và nội dung dài cùng tồn tại, bạn kiểm tra box sizing, min-width và từ không thể ngắt như thế nào?
Một header được position: sticky ở đầu trang nhưng table header cũng sticky với top 0 gây chồng lên nhau; bạn thiết kế offset, stacking order và test scroll ở nhiều độ cao header ra sao?
Một ảnh lazy-loaded không khai báo kích thước làm nội dung bên dưới nhảy vị trí khi tải xong; bạn dự trữ không gian bằng kích thước và aspect-ratio, rồi đo layout shift như thế nào?
Một thanh điều hướng có logo, nhóm liên kết và nút đăng nhập, trên màn hình nhỏ nhóm liên kết dài đẩy nút ra ngoài; bạn thiết kế Flexbox với wrap hoặc overflow theo yêu cầu sử dụng như thế nào?
Một row hiển thị ảnh nhỏ và tiêu đề URL dài, nhưng tiêu đề khiến toàn bộ row vượt container dù flex-shrink đã bật; bạn phân tích min-width auto của flex item và cách ngắt từ như thế nào?
Một form có label cố định và input phải chiếm phần không gian còn lại, nhưng cột input không co trên mobile; bạn dùng flex-basis, min-width và gap để đạt bố cục mong muốn như thế nào?
Một danh sách card sản phẩm có chiều cao mô tả khác nhau nhưng nút mua cần nằm thẳng hàng ở đáy từng card; bạn tổ chức flex-direction theo cột và auto margin như thế nào?
Một banner có hai nút, nút phụ phải nằm cuối hàng dù số nút có thể thay đổi; bạn dùng auto margin trong flex và kiểm thử ở chiều viết RTL như thế nào?
Một thanh bộ lọc có các chip theo nội dung, cần xuống dòng khi không đủ chỗ mà vẫn giữ khoảng cách đều; bạn dùng flex-wrap và gap để tránh các chip bị kéo giãn như thế nào?
Một cột flex có khu vực danh sách cuộn và ô nhập tìm kiếm không cuộn, nhưng danh sách lại kéo chiều cao vượt viewport; bạn lựa chọn min-height, flex và overflow như thế nào?
Một dashboard cần căn giữa một trạng thái rỗng nhưng không muốn dòng chữ dài bị ép thành một hàng; bạn thiết kế căn theo hai trục và max-width cho nội dung như thế nào?
Một dãy ô thống kê cần chiều rộng đều nhau khi dữ liệu có số dài khác nhau; bạn so sánh flex: 1 với việc dùng flex-basis và min-width để tránh ô bị lệch như thế nào?
Một thanh hành động có các button theo nhóm trái và phải, khi zoom 200% phải xuống dòng nhưng vẫn giữ thứ tự thao tác; bạn thiết kế flex-wrap, nhóm và test focus order ra sao?
Một component avatar và tên người dùng bị avatar thu nhỏ khi tên dài, mặc dù avatar cần luôn 48px; bạn xác định thuộc tính shrink và quy tắc tối thiểu như thế nào?
Một bộ nút chọn ngôn ngữ có label dài tại locale tiếng Đức, yêu cầu không tràn ở màn hình 320px; bạn thiết kế flex-wrap hoặc flex-direction thích ứng và kiểm tra bằng văn bản thực như thế nào?
Một giao diện chat có thanh nhập ở đáy và danh sách tin nhắn bên trên cần chiếm phần còn lại, bạn tổ chức flex column để chỉ danh sách cuộn và không che bàn phím ảo ra sao?
Một danh sách sản phẩm cần hiển thị 2 cột trên tablet nhưng mỗi item có width dựa trên min-content, bạn so sánh Flexbox wrap với Grid để chọn công cụ đúng theo ràng buộc như thế nào?
Một menu dùng CSS order để đẩy mục khuyến mại lên đầu trên mobile nhưng thứ tự tab vẫn theo DOM, bạn đánh giá tính tiếp cận và thiết kế lại thứ tự nội dung như thế nào?
Một toolbar có một spacer rỗng được dùng để đẩy action cuối, nhưng chiều rộng thay đổi làm spacer gây tràn; bạn thay spacer bằng cơ chế Flexbox nào và kiểm tra các kích thước như thế nào?
Một giao diện cần badge và tiêu đề ngắn nằm giữa chiều cao card nhưng badge có line-height khác, bạn phân tích align-items và baseline alignment trước khi sửa như thế nào?
Một danh sách sản phẩm cần tự chuyển từ bốn cột sang hai hoặc một cột theo chiều rộng vùng chứa mà không có breakpoint cố định; bạn thiết kế Grid với repeat và minmax như thế nào?
Một dashboard có sidebar rộng cố định tương đối và vùng nội dung chiếm phần còn lại, nhưng bảng dữ liệu dài khiến cột nội dung bị đẩy tràn; bạn kiểm tra minmax(0, 1fr) và overflow như thế nào?
Một giao diện hồ sơ gồm avatar, thông tin và nút hành động cần thay bố cục theo hai breakpoint; bạn thiết kế grid-template-areas và kiểm tra thứ tự đọc/DOM ra sao?
Một bảng thẻ được tạo theo dữ liệu API có số lượng biến động, bạn so sánh auto-fill với auto-fit để tránh các cột trống chiếm chỗ ngoài dự tính như thế nào?
Một trang có các card theo chiều cao khác nhau, khi một card dài làm hàng Grid cao và tạo khoảng trống ở card khác; bạn cân nhắc yêu cầu thiết kế trước khi chọn stretch, align-self hay cấu trúc khác như thế nào?
Một khu vực biểu đồ phải chiếm hai cột còn card ghi chú chỉ chiếm một, nhưng trên mobile mọi thứ thành một cột; bạn tổ chức grid-column và responsive placement sao cho không chồng như thế nào?
Một thiết kế có ảnh hero chồng lên tiêu đề trên desktop và tách thành hai khối trên mobile; bạn dùng Grid layers và kiểm soát stacking order thế nào để nội dung vẫn đọc được?
Một component card có phần header, nội dung và footer cần căn thẳng với card lân cận dù cấu trúc lồng nhau; bạn đánh giá dùng subgrid và fallback nếu browser đích chưa hỗ trợ như thế nào?
Một grid với grid-auto-flow: dense lấp các lỗ trống bằng card tới sau, nhưng thứ tự hiển thị khác thứ tự DOM; bạn kiểm tra hậu quả cho keyboard navigation và screen reader như thế nào?
Một bố cục tạp chí có thẻ nổi bật span ba track, đôi lúc số card cuối không đủ chỗ; bạn thiết kế explicit và implicit grid tracks để tránh khoảng trống bất thường ra sao?
Một form địa chỉ chia các trường thành hai cột trên desktop và một cột trên mobile, nhưng trường ghi chú phải chiếm cả hàng; bạn tạo quy tắc grid-column span mà không cần class cho từng vị trí như thế nào?
Một dashboard có nhiều vùng lồng nhau mỗi vùng tự tạo grid gaps, gây khoảng cách không đều; bạn xác định hệ thống spacing token và chính sách gap chung như thế nào?
Một phần nội dung chứa chuỗi mã không thể ngắt trong một grid item làm tăng chiều rộng track, bạn đánh giá min-content sizing và kiểm tra giải pháp min-width cùng overflow như thế nào?
Một card cần căn icon với dòng tiêu đề đầu nhưng mô tả có thể nhiều dòng, bạn tổ chức Grid hàng/cột và align-self để icon không bị căn giữa toàn khối như thế nào?
Một bố cục album có ảnh các tỉ lệ khác nhau và yêu cầu không bị méo khi mỗi ô Grid có kích thước chuẩn, bạn phối hợp aspect-ratio và object-fit như thế nào?
Một phần sidebar có hai khu vực sticky ở các hàng Grid khác nhau nhưng hàng kéo giãn theo nội dung chính, bạn chẩn đoán align-items, stretch và điều kiện sticky ra sao?
Một trang báo cáo dùng nested Grid có tỷ lệ cột phần trăm và gap khiến tổng chiều rộng vượt container, bạn so sánh fr unit với percentage tracks để sửa như thế nào?
Một thẻ sản phẩm được đặt trong cột sidebar hẹp và trang danh sách rộng cùng lúc, nhưng viewport breakpoint giống nhau; bạn chọn container queries thay media queries để thay bố cục thẻ như thế nào?
Một component muốn áp dụng @container theo inline-size nhưng style không kích hoạt dù vùng cha đã đổi rộng; bạn kiểm tra container-type và ancestor query container như thế nào?
Một thẻ thông tin có bản compact khi container hẹp, nhưng chính thẻ không thể query kích thước của nó theo cách dự kiến; bạn thiết kế wrapper query container và kiểm thử ngưỡng ra sao?
Một bảng điều khiển nằm trong iframe có viewport riêng, trong khi container được co bởi sidebar; bạn xác định breakpoint theo viewport iframe hay width container phù hợp như thế nào?
Một trang có vùng nội dung max-width 1200px, nhưng card trong cột thứ ba trở nên hẹp ở nhiều kích thước trung gian; bạn thiết kế mức chuyển layout dựa trên đo lường nội dung như thế nào?
Một ứng dụng cần thẻ responsive mà trình duyệt mục tiêu có hỗ trợ container queries không đồng đều; bạn xác định fallback qua @supports và kiểm thử tính dùng được như thế nào?
Một landing page phải hoạt động ở màn hình 320px, 768px và 1440px, nhưng cỡ chữ thay đổi đột ngột giữa các breakpoint; bạn dùng clamp cùng giới hạn tối thiểu/tối đa để tạo nhịp chữ mượt như thế nào?
Một form ở mobile ngang có keyboard ảo khiến đơn vị 100vh làm nút submit bị che; bạn đánh giá viewport units động và fallback CSS khi bàn phím xuất hiện như thế nào?
Một gallery dùng media query định hướng portrait/landscape, nhưng tablet chia màn hình làm diện tích thực thay đổi; bạn chọn điều kiện responsive phản ánh không gian có sẵn như thế nào?
Một component có button chỉ hiện trạng thái hover trên desktop, nhưng máy bảng dùng cảm ứng vẫn có width lớn; bạn dùng media features hover và pointer để quyết định hiển thị ra sao?
Một giao diện responsive có sidebar chuyển thành menu nổi, nhưng khi phóng to 400% sidebar vẫn chiếm chỗ; bạn kiểm tra tính tái bố cục theo CSS pixels và input không cần cuộn ngang như thế nào?
Một bảng dữ liệu có 12 cột, nếu ép co tất cả trên mobile thì chữ không đọc được; bạn thiết kế vùng scroll có nhãn, cột quan trọng và test thao tác bàn phím như thế nào?
Một component card có container query thay đổi font-size của các phần tử làm container dao động tại đúng breakpoint; bạn phân tích chu kỳ bố cục và thiết kế điều kiện ổn định hơn như thế nào?
Một trang hỗ trợ chế độ split-screen trên tablet, khi mở panel bên phải thì bảng card bị thu nhỏ mà viewport không đổi; bạn kiểm thử component responsive với kích thước vùng chứa độc lập ra sao?
Một navigation có ngưỡng chuyển sang hamburger dựa trên số lượng mục khác nhau theo locale, bạn chọn breakpoint theo kích thước nội dung thực và kiểm thử bản dịch dài như thế nào?
Một thiết kế dùng CSS custom properties cho khoảng cách theo breakpoint, nhưng child component lồng trong container nhỏ cần spacing khác; bạn phối hợp biến cục bộ với container query như thế nào?
Một trang có cột nội dung với text dài và sidebar cố định, tại viewport trung bình cả hai cộng lại gây overflow; bạn chọn mức ngắt bố cục sau khi tính min-content width như thế nào?
Một thành phần quảng cáo được nhúng ở nhiều host có container width thay đổi khó đoán, bạn xác định contract CSS responsive và bộ test visual cho các chiều rộng container như thế nào?
Một trang tin đa ngôn ngữ dùng font hiển thị chỉ có ký tự Latin, khiến tiếng Việt mất dấu hoặc dùng fallback khác chiều cao dòng; bạn thiết kế font stack và kiểm tra glyph coverage như thế nào?
Một website dùng webfont lớn khiến lúc tải xong tiêu đề đổi độ rộng gây layout shift; bạn chọn font-display, preload cần thiết và font metrics fallback để hạn chế nhảy giao diện như thế nào?
Một trang tài chính có bảng số liệu đang cập nhật, chữ số có độ rộng thay đổi làm cột dao động liên tục; bạn kiểm tra font-variant-numeric và tính đều đặn của cột ra sao?
Một biểu mẫu dùng cỡ chữ 12px ở desktop và nhỏ hơn nữa trên mobile, khiến người dùng zoom không đọc được; bạn thiết kế thang typography dựa trên rem và nhu cầu phóng to như thế nào?
Một tiêu đề dài trong thẻ tin bị cắt quá sớm khi dịch sang tiếng Đức, bạn đánh giá line-clamp, overflow-wrap và khả năng truy cập nội dung đầy đủ như thế nào?
Một đường dẫn URL rất dài trong mô tả sản phẩm làm tràn card dù card có width hợp lệ; bạn chọn overflow-wrap hay word-break để ngắt dòng mà vẫn dễ đọc như thế nào?
Một trang bài viết có line-height đặt bằng px khiến chữ chồng lên nhau khi người dùng tăng font-size; bạn chọn line-height theo tỷ lệ và kiểm tra ở zoom 200% như thế nào?
Một đoạn văn tự căn hai lề tạo khoảng trắng lớn trong bản tiếng Việt, bạn so sánh text-align, hyphens và độ rộng dòng để giữ trải nghiệm đọc như thế nào?
Một nút có nhãn viết hoa hoàn toàn bằng text-transform nhưng công nghệ hỗ trợ vẫn cần đọc tên chuẩn, bạn đánh giá tác động CSS với ngữ nghĩa văn bản và kiểm tra như thế nào?
Một trang có tiêu đề sử dụng balance wrapping trên browser hỗ trợ, nhưng browser cũ không có tính năng; bạn chọn progressive enhancement và test cấu trúc không bị tràn như thế nào?
Một hệ thống có font variable với nhiều trục weight/width, nhưng người dùng báo font quá nặng trong một vùng; bạn kiểm tra font-face descriptors, font-weight mapping và fallback như thế nào?
Một giao diện hiển thị log có thụt dòng và nhiều khoảng trắng, nhưng cùng kiểu typography đang làm mất định dạng; bạn quyết định white-space phù hợp và xử lý dòng dài ra sao?
Một trang có số liệu dạng tiền tệ và ký hiệu ở nhiều locale, dù dữ liệu đã format đúng nhưng phần chữ lẫn số bị lệch baseline; bạn kiểm tra font stack, line-height và alignment như thế nào?
Một thiết kế dùng text-decoration để chỉ liên kết, nhưng khi hover link chỉ đổi màu khiến người dùng khó nhận ra; bạn xây trạng thái underline và focus mà không làm chữ dịch vị trí như thế nào?
Một trang đọc tiếng Ả Rập đặt padding-inline nhưng icon vẫn nằm sai bên khi direction chuyển sang rtl; bạn kiểm tra writing direction, inline alignment và thứ tự icon như thế nào?
Một bố cục văn bản phải giữ chiều dài dòng dễ đọc trên màn hình rất rộng, nhưng phần giới thiệu và bảng cần chiều rộng khác nhau; bạn xác định max-inline-size bằng đơn vị ký tự và test nội dung dài như thế nào?
Một ứng dụng có ba thương hiệu dùng chung component nhưng bảng màu khác nhau; bạn tổ chức semantic CSS custom properties thay vì hardcode hex trên từng button và kiểm chứng đổi theme như thế nào?
Một website có chế độ sáng và tối nhưng popup vẫn sáng trong dark mode; bạn thiết kế biến theo theme, tính kế thừa và kiểm thử component được render bằng portal ra sao?
Một nút màu xanh trên nền xám đạt tương phản ở trạng thái mặc định nhưng không đạt khi disabled; bạn đánh giá yêu cầu hiển thị trạng thái, độ tương phản và tín hiệu ngoài màu như thế nào?
Một biểu đồ dùng đỏ và xanh để chỉ tăng giảm, người dùng khó phân biệt màu vẫn phải hiểu dữ liệu; bạn bổ sung nhãn, dấu hiệu hình dạng và quy tắc CSS cho high-contrast mode như thế nào?
Một hệ thống chuyển theme dựa trên prefers-color-scheme nhưng vẫn cho phép người dùng chọn thủ công; bạn xác định ưu tiên setting và chính sách cập nhật style khi OS đổi chế độ ra sao?
Một trang dùng nền gradient sáng dưới tiêu đề trắng, một vùng gradient làm chữ thiếu tương phản; bạn điều chỉnh overlay, token màu và kiểm tra tương phản tại nhiều vị trí như thế nào?
Một form báo lỗi chỉ tô viền đỏ quanh input mà không có thông điệp; bạn kết hợp màu trạng thái với icon, text và style focus để thông tin không phụ thuộc màu như thế nào?
Một ứng dụng dùng color-scheme: dark nhưng control gốc của browser trông khác các thành phần tùy chỉnh; bạn đánh giá khai báo color-scheme và kiểm tra native controls như thế nào?
Một nút có opacity thấp để biểu thị disabled nhưng khi đặt trên nền màu khác trở nên khó đọc; bạn thiết kế token disabled theo từng nền và test contrast trong nhiều theme như thế nào?
Một design system muốn tạo màu viền từ foreground/background bằng color-mix, nhưng cần hỗ trợ browser cũ; bạn thiết kế fallback CSS và kiểm chứng ở forced-colors mode như thế nào?
Một giao diện hỗ trợ forced-colors nhưng icon thông báo biến mất do dùng background-image chỉ có màu; bạn xác định fallback với văn bản hoặc system colors như thế nào?
Một bảng có các badge trạng thái success, warning và danger, trong chế độ dark bị lẫn với màu nền; bạn tạo semantic tokens cho nền, chữ, viền và test độ tương phản như thế nào?
Một landing page có shadow tím nhạt để phân cấp card, nhưng dưới chế độ tương phản cao shadow không thấy; bạn thiết kế thêm border rõ ràng để giữ nhận biết các vùng như thế nào?
Một nút có hover làm thay đổi background nhưng CSS transition tạo trạng thái trung gian chữ kém tương phản; bạn xác định màu đầu-cuối và hiệu ứng chuyển an toàn như thế nào?
Một trang cho phép chọn màu accent cá nhân, nhưng giá trị có thể gần màu nền khiến chữ không đọc được; bạn xây quy trình kiểm tra contrast và giới hạn giá trị màu qua token như thế nào?
Một dashboard có animation trượt card khi tải dữ liệu nhưng người dùng bật prefers-reduced-motion; bạn thiết kế đường thay thế không gây chuyển động lớn và test cả hai cài đặt như thế nào?
Một menu mở bằng transition transform làm phần tử còn nhận focus khi đang ẩn, bạn phối hợp trạng thái CSS và điều khiển focus ở tầng ứng dụng như thế nào?
Một modal dùng animation opacity và scale, nhưng khi người dùng mở nhanh rồi đóng ngay, animation kết thúc sai trạng thái; bạn thiết kế các trạng thái enter/exit và kiểm tra thao tác liên tục như thế nào?
Một bảng có hàng mới nhấp nháy để gây chú ý nhưng người dùng nhạy cảm với chuyển động; bạn chọn cách nhấn mạnh tĩnh hoặc giảm tần suất animation ra sao?
Một trang có thanh tiến độ tải file dùng animation liên tục, nhưng trạng thái thực chỉ cập nhật từng phần trăm; bạn tách thông tin tiến độ thật khỏi hiệu ứng thị giác và kiểm thử reduced-motion như thế nào?
Một button có transition width khi hover khiến các button cạnh bên dịch vị trí; bạn thay đổi cơ chế hiệu ứng để tránh reflow và đo layout shift như thế nào?
Một gallery dùng parallax khi cuộn nhưng thiết bị cấu hình yếu giật khung hình; bạn đánh giá tính cần thiết, chi phí scroll và phương án tắt hiệu ứng trên thiết bị phù hợp như thế nào?
Một danh sách card xuất hiện tuần tự với delay dài khiến nội dung đến muộn dù mạng đã xong; bạn thiết kế thời lượng, trạng thái hiển thị tức thời và test tác vụ khẩn cấp như thế nào?
Một thanh navigation có smooth scrolling tới section nhưng header sticky che đích; bạn thiết kế scroll-margin và ưu tiên reduced-motion như thế nào?
Một tooltip mờ dần khi mất hover nhưng người dùng keyboard cần đọc nội dung trước khi biến mất; bạn điều phối focus/hover states và thời gian animation như thế nào?
Một app có vòng xoay chờ dùng keyframes, khi chuyển sang chế độ high-contrast vòng xoay không còn thấy; bạn bổ sung trạng thái text hoặc viền có tương phản phù hợp ra sao?
Một animation card flip sử dụng preserve-3d làm nội dung mặt sau bị ngược với screen reader; bạn kiểm tra ngữ nghĩa ẩn/hiện và giải pháp điều hướng không phụ thuộc phép biến đổi như thế nào?
Một overlay loading có transition fade-out nhưng vẫn chặn click sau khi đã trong suốt; bạn kiểm tra pointer-events và trạng thái tương tác sau kết thúc transition như thế nào?
Một ứng dụng muốn dùng View Transitions API cho chuyển trang nhưng một số browser không hỗ trợ; bạn xác định cách fallback CSS và test chức năng chuyển trang vẫn hoàn chỉnh như thế nào?
Một hiệu ứng hover dùng will-change trên hàng trăm card ngay cả khi không tương tác làm tăng bộ nhớ đồ họa; bạn kiểm tra phạm vi sử dụng will-change và hiệu quả khi profiling như thế nào?
Một menu dropdown được animating với height auto và thay đổi nội dung theo locale, bạn chọn cách biểu diễn trạng thái và đo layout để không cắt nội dung khi mở như thế nào?
Một trang quản trị xóa outline của mọi button để hợp thiết kế, người dùng bàn phím không biết vị trí focus; bạn tổ chức :focus-visible với kiểu hiển thị rõ và kiểm thử Tab/Shift+Tab như thế nào?
Một layout hai cột dùng order trong Flexbox để chuyển sidebar lên trước trên mobile, nhưng trình tự đọc của screen reader vẫn theo DOM; bạn thiết kế lại thứ tự nguồn và bản responsive như thế nào?
Một button icon chỉ có SVG không có tên hiển thị, CSS tooltip chỉ xuất hiện khi hover; bạn phối hợp yêu cầu accessible name và style hiển thị khi focus như thế nào?
Một menu chỉ xuất hiện khi hover khiến người dùng chỉ dùng bàn phím không mở được; bạn bổ sung trạng thái focus-within hoặc tương tác JS và kiểm tra điều hướng như thế nào?
Một trang e-commerce khi zoom 400% xuất hiện cuộn ngang cả hai chiều để đọc đoạn mô tả ngắn; bạn chẩn đoán fixed widths và bố cục reflow theo yêu cầu tiếp cận như thế nào?
Một thẻ card có toàn bộ vùng click nhưng chứa thêm button yêu thích bên trong, trạng thái hover và focus bị lẫn; bạn tạo CSS phân biệt hai mục tiêu tương tác như thế nào?
Một form có placeholder mờ được dùng thay label, khi người dùng nhập không còn thông tin trường; bạn xác định giới hạn của CSS và đề xuất cấu trúc nhãn cùng style đáp ứng như thế nào?
Một trang báo lỗi validation bằng cách tô input đỏ nhưng thông báo nằm xa input; bạn phối hợp style focus, vị trí thông báo và quan hệ trường-lỗi để người dùng dễ sửa như thế nào?
Một tiêu đề section được cắt bằng line-clamp khiến nội dung quan trọng không đọc hết ở zoom lớn; bạn kiểm thử khả năng mở rộng và chiến lược hiển thị đầy đủ như thế nào?
Một bảng có hàng focus outline bị clip do overflow hidden của parent, bạn điều chỉnh overflow hoặc outline-offset để chỉ báo focus vẫn nhìn thấy như thế nào?
Một button disabled dùng opacity 0.2 làm biểu tượng quá nhạt, nhưng trạng thái vẫn cần nhận biết; bạn thiết kế style disabled có contrast và dấu hiệu thay thế như thế nào?
Một trang có chuyển động tự động kéo dài khi xuất hiện thông báo, người dùng bật reduced-motion; bạn cung cấp cách giảm/tắt chuyển động và kiểm chứng điều khiển không bị ảnh hưởng ra sao?
Một giao diện có vùng điều hướng dính ở đầu trang và skip link tới main, nhưng khi focus main bị header che; bạn thiết kế vị trí và scroll offset để skip link hoạt động như thế nào?
Một tài liệu tiếng Việt có nhiều liên kết được phân biệt chỉ bằng màu, trong forced-colors mọi liên kết trông giống văn bản; bạn thêm dấu gạch chân và style focus như thế nào?
Một nút có target nhỏ và các nút kế bên sát nhau trên điện thoại, khiến thao tác cảm ứng nhầm; bạn thiết kế padding/hit area mà không phá bố cục hẹp như thế nào?
Một component có nội dung ẩn bằng visibility nhưng screen reader và focus behavior thay đổi theo trạng thái; bạn lựa chọn CSS hiding kết hợp trạng thái DOM để không để focus vào phần ẩn như thế nào?
Một trang biểu mẫu với text spacing do người dùng tăng làm nhãn tràn lên input, bạn kiểm thử line-height, khoảng cách đoạn và bố cục ở các giá trị spacing tùy chỉnh như thế nào?
Một panel trợ giúp hiển thị sau phần tử trigger nhưng dùng position absolute đè lên nội dung kế cận, bạn kiểm tra khả năng tiếp cận khi zoom, phóng chữ và chuyển sang mobile như thế nào?
Một hệ thống form dùng input, select và textarea với kích thước mặc định khác nhau giữa browser, bạn xây style nhất quán mà vẫn giữ dấu hiệu focus và chức năng native như thế nào?
Một ô nhập tìm kiếm có icon đặt trong cùng khung, nhưng ở chiều RTL icon che văn bản; bạn dùng logical padding và căn icon để xử lý hai hướng viết như thế nào?
Một checkbox tùy chỉnh dùng pseudo-element để vẽ trạng thái checked, nhưng ở forced-colors dấu tick biến mất; bạn thiết kế accent-color hoặc fallback giữ khả năng nhận biết như thế nào?
Một nhóm radio hiển thị thành card có viền được chọn, người dùng có thể chọn bằng phím mũi tên; bạn áp dụng CSS trạng thái checked/focus mà không ẩn input khỏi accessibility tree như thế nào?
Một input số trên iOS bị zoom tự động khi focus vì chữ quá nhỏ, bạn điều chỉnh typography và spacing mà không vô hiệu zoom của người dùng ra sao?
Một form có tooltip hướng dẫn nằm cạnh label, khi lỗi xuất hiện cả tooltip và thông báo che nhau; bạn thiết kế dòng chảy layout và quy tắc responsive thay vì đặt tuyệt đối tất cả như thế nào?
Một nút submit đang loading cần giữ chiều rộng để giao diện không giật khi text đổi thành spinner; bạn chọn min-inline-size, alignment và thay đổi content accessibility như thế nào?
Một ô textarea cho phép người dùng kéo giãn nhưng phá vỡ cột form khi kéo quá rộng; bạn đặt giới hạn resize và kích thước tối đa mà vẫn hỗ trợ nội dung dài như thế nào?
Một bảng điều khiển có tabs nhiều tên dài, trên mobile cần cuộn ngang khu vực tab mà không cuộn toàn trang; bạn thiết kế overflow, focus visibility và dấu hiệu còn nội dung như thế nào?
Một dropdown menu hiển thị dưới nút và có thể chạm mép viewport, bạn sử dụng CSS anchor positioning nếu được hỗ trợ hoặc cơ chế bố trí dự phòng như thế nào?
Một bảng nhiều cột có cột đầu sticky để giữ ngữ cảnh, nhưng box-shadow và z-index làm ô header bị che; bạn phối hợp background, stacking contexts và vùng cuộn như thế nào?
Một component toast xuất hiện trên màn hình hẹp cùng bàn phím ảo, cần không che trường nhập; bạn chọn vị trí, max-width và khoảng cách theo viewport thực như thế nào?
Một thanh tìm kiếm có nút Clear chỉ xuất hiện khi có dữ liệu, nhưng layout nhảy mỗi lần nút hiện; bạn thiết kế vùng dự trữ icon và chuyển trạng thái tương tác như thế nào?
Một card thông báo có title ngắn, body dài và nút dismiss ở góc, trên viewport nhỏ nút che mất chữ; bạn chọn Grid hoặc Flexbox và khoảng trống tương ứng như thế nào?
Một progress bar sử dụng background gradient để phân biệt các mức nguy cơ, nhưng không hiển thị nhãn số; bạn phối hợp CSS và nội dung ngữ nghĩa để thông tin còn rõ ở forced-colors mode ra sao?
Một danh sách dữ liệu có skeleton loading dài hơn nội dung thực gây layout shift khi load hoàn tất; bạn thiết kế khung dự trữ và độ cao tối thiểu của item để hạn chế nhảy giao diện như thế nào?
Một trang hóa đơn trông đúng trên màn hình nhưng khi in bị mất sidebar thông tin khách hàng và xuất nút điều hướng; bạn thiết kế @media print riêng và kiểm tra preview nhiều trang như thế nào?
Một báo cáo dài có các card KPI cần giữ nguyên khối trên một trang in, nhưng biểu đồ nhiều trang khiến card bị chia đôi; bạn dùng break-inside có chọn lọc và đánh giá khi khối quá lớn như thế nào?
Một bảng giao dịch dài được in qua nhiều trang nhưng tiêu đề cột chỉ xuất hiện ở trang đầu; bạn thiết kế cấu trúc table và style print để trình duyệt có thể lặp lại phần header như thế nào?
Một trang hợp đồng có heading nằm cuối trang in còn đoạn văn nằm ở trang sau, bạn điều chỉnh break-before, break-after hoặc quy tắc giữ cùng nội dung như thế nào?
Một báo cáo được thiết kế nền tối trên màn hình nhưng máy in không in màu nền, khiến chữ trắng không thấy; bạn xây print color tokens và kiểm thử trên chế độ bỏ background graphics như thế nào?
Một tài liệu in cần khổ A4, lề rõ ràng và số trang, nhưng browser hỗ trợ @page khác nhau; bạn xác định mức hỗ trợ, fallback và quy trình kiểm tra bản in PDF như thế nào?
Một danh mục sản phẩm có ảnh lớn full-width trên desktop nhưng khi in làm tràn giấy và cắt ảnh; bạn giới hạn kích thước hình và quy tắc tỷ lệ trong print stylesheet như thế nào?
Một trang tham khảo có liên kết quan trọng nhưng khi in chỉ còn chữ không thể nhấn; bạn chọn cách hiển thị URL nguồn trong phiên bản in mà không làm nhiễu mọi link điều hướng như thế nào?
Một biểu mẫu được in để ký tay có input browser và nút submit, bạn tạo vùng ký rõ nét và ẩn các control không cần thiết nhưng vẫn giữ nhãn trường như thế nào?
Một timeline sự kiện được layout ngang với sticky elements trên màn hình nhưng bản in bị cắt; bạn thiết kế layout tĩnh theo chiều dọc cho print mà vẫn giữ thứ tự dữ liệu ra sao?
Một bảng báo cáo có cột biểu tượng trạng thái chỉ dùng màu, trên máy in đen trắng không phân biệt được; bạn bổ sung nhãn và dấu hiệu hình dạng rồi kiểm thử grayscale như thế nào?
Một trang có font web riêng không được tải trong môi trường in ngoại tuyến, bạn thiết kế font stack và ngắt dòng bảo đảm nội dung không mất sau fallback như thế nào?
Một tài liệu nhiều hình và chú thích cần giữ mỗi hình cùng caption qua page break, nhưng nhiều hình kích thước vượt chiều cao một trang; bạn xây giới hạn kích thước và kiểm tra layout print như thế nào?
Một ứng dụng có CSS dùng đơn vị vh để đặt khung nội dung, khi in nhiều trang chỉ thấy trang đầu; bạn thay đổi giới hạn height và overflow trong print mode ra sao?
Một trang tin có layout thay đổi nhiều sau khi tải font và ảnh, bạn xác định nguyên nhân layout shift bằng DevTools và chỉnh kích thước dự trữ trong CSS như thế nào?
Một danh sách có hàng nghìn card ẩn phía dưới viewport khiến initial render chậm, bạn đánh giá content-visibility và contain-intrinsic-size cùng chiến lược kiểm tra kích thước ước lượng như thế nào?
Một animation chạy bằng top/left gây frame drops khi có nhiều thành phần chuyển động, bạn so sánh chi phí layout/paint với transform và xác minh bằng performance profile như thế nào?
Một dashboard có nhiều filter, backdrop-filter và box-shadow trên overlay gây giảm FPS ở thiết bị yếu; bạn đo paint/compositing cost và thiết kế fallback hình ảnh như thế nào?
Một codebase có hàng chục nghìn CSS selectors toàn cục và nhiều :has phức tạp, bạn dùng công cụ profile style recalculation để tìm selector tốn chi phí trước khi tối ưu như thế nào?
Một landing page tải 400KB CSS nhưng chỉ dùng phần nhỏ ở màn hình đầu, bạn đánh giá critical CSS, chia stylesheet và kiểm tra FOUC trước/sau thay đổi như thế nào?
Một CSS reset thay đổi trong bản cập nhật khiến nút bấm và bảng biểu của nhiều module sai kích thước, bạn thiết kế visual regression tests theo component và breakpoint như thế nào?
Một thư viện sử dụng @import lồng nhiều lớp, ảnh hưởng thời gian nhận style; bạn tổ chức lại tải CSS và đo mạng để kiểm chứng cải thiện render blocking như thế nào?
Một widget động dùng transition trên width và height trong mỗi lần mở menu, gây nhiều layout recalculations; bạn kiểm tra DevTools timeline và quyết định khi nào cần thay cơ chế như thế nào?
Một component có nhiều lớp containment để tăng tốc nhưng popup bị cắt và sticky không hoạt động như trước; bạn phân tích tác động của contain và điều chỉnh giới hạn theo từng phần như thế nào?
Một trang đổi từ desktop sang mobile trong visual test nhưng screenshot có khác biệt font do hệ điều hành, bạn thiết kế baseline có kiểm soát font và ngưỡng khác biệt như thế nào?
Một lỗi responsive chỉ xảy ra ở nội dung tiếng Đức có tên sản phẩm dài, bạn xây bộ test với dữ liệu văn bản dài, RTL và kích thước viewport nhỏ để phát hiện từ sớm như thế nào?
Một sản phẩm thay đổi token spacing trong design system và làm lệch hàng trăm card, bạn thiết lập kiểm thử hồi quy CSS theo trạng thái, theme và độ rộng container như thế nào?
Một nhóm dùng utility classes và stylesheet component cùng lúc làm specificity tăng khó kiểm soát; bạn thiết kế lint rules và cascade layers để giảm phụ thuộc !important như thế nào?
Một website có chế độ dark mode nhưng ứng dụng tải lại stylesheet lớn mỗi lần đổi theme, gây giật giao diện; bạn so sánh theme bằng custom properties với việc thay file CSS và đo kết quả như thế nào?
Một form có animation skeleton, bảng dữ liệu và modal mở trong cùng trang gây thời gian style recalculation tăng, bạn phân biệt bottleneck CSS với JavaScript DOM mutations bằng profile như thế nào?
Một trang có ảnh hero lớn cần responsive nhưng CSS background-image luôn tải ảnh độ phân giải cao trên mobile, bạn đánh giá image-set và media queries để chọn nguồn ảnh như thế nào?
Một ứng dụng muốn xác nhận giao diện hoạt động trên Chromium, Firefox và WebKit với các tính năng Grid/subgrid/container queries, bạn xây ma trận test và cách chấp nhận fallback như thế nào?
Một bộ kiểm thử tự động chỉ chụp screenshot trạng thái mặc định nên bỏ sót focus, hover, disabled và lỗi form; bạn thiết kế tập trạng thái visual regression cùng kiểm tra keyboard như thế nào?
Một giao diện có lỗi z-index chỉ xuất hiện khi mở modal phía trên sticky header, bạn xây test nhiều stacking contexts, overlay và scroll trước khi phát hành như thế nào?
