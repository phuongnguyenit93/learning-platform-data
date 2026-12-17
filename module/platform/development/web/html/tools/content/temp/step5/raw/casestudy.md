Một nhóm xây trang giới thiệu sản phẩm bằng hệ thống template HTML và chèn trực tiếp phần mô tả do người bán nhập, khiến nội dung chứa thẻ không mong muốn được diễn giải như HTML thay vì văn bản an toàn.
Một website dùng template engine có auto-escaping cho nội dung bài viết nhưng người phát triển đánh dấu toàn bộ chuỗi CMS là HTML an toàn, khiến một đoạn nhập liệu có thể thực thi mã ngoài ý muốn trong trình duyệt.
Một template tạo đường dẫn liên kết từ mã sản phẩm được chèn vào thuộc tính href, nhưng nhóm chỉ escape dấu ngoặc nhọn mà không kiểm tra scheme của URL nên liên kết có thể dẫn tới đích không được phép.
Một mẫu HTML chung chứa đoạn head, header và footer được sao chép vào hàng chục trang thay vì dùng layout kế thừa, khiến một thay đổi menu quan trọng bị bỏ sót ở vài trang sau khi phát hành.
Một landing page dùng layout cơ sở với block nội dung tùy biến nhưng template con ghi đè luôn phần metadata chung, khiến trang sau build mất charset và viewport trên trình duyệt di động.
Một nhóm chia giao diện thành các partial cho thẻ sản phẩm và truyền thiếu tên trường của ngữ cảnh, khiến ảnh và giá của một số sản phẩm biến mất mà template vẫn tạo ra file HTML hợp lệ về cú pháp.
Một bảng danh sách sự kiện được sinh bằng vòng lặp template nhưng khi dữ liệu rỗng, file đầu ra chỉ còn bảng không có hướng dẫn; người dùng tưởng hệ thống chưa tải xong thay vì không có sự kiện.
Một hệ thống sinh danh sách tin tức bằng template và đặt cùng id cho mỗi thẻ được lặp, khiến liên kết fragment và các điều khiển liên kết nhãn hoạt động sai khi nhiều bản tin xuất hiện.
Một trình tạo trang dùng macro để xuất thẻ card nhưng truyền tiêu đề chứa ký tự ampersand và dấu nháy, khiến template tự ghép chuỗi thuộc tính và tạo ra DOM khác dữ liệu biên tập.
Một bộ sinh trang nhận dữ liệu YAML cho nút kêu gọi hành động, nhưng mục tiêu URL và nhãn nút được gắn vào template với cùng quy tắc escape, khiến có liên kết lỗi và văn bản hiện ký tự mã hóa.
Một website hỗ trợ nhiều ngôn ngữ bằng template dùng chung nhưng chỉ thay nội dung bài mà không thay lang trên html, khiến trình đọc màn hình phát âm sai bản dịch sau khi xuất bản.
Một hệ thống xây trang địa phương hóa từ cùng nội dung nguồn nhưng định dạng ngày và số bằng quy tắc máy build, khiến trang của hai ngôn ngữ có biểu diễn tiền tệ không phù hợp người đọc.
Một pipeline sinh các trang sản phẩm từ template và dữ liệu CMS nhưng gọi API từng ảnh trong mỗi vòng lặp render, khiến thời gian build tăng mạnh khi số sản phẩm lên hàng chục nghìn.
Một hệ thống cache kết quả render theo tên template mà không tính phiên bản dữ liệu CMS, khiến người biên tập lưu nội dung mới nhưng trang tĩnh được xuất vẫn giữ bản cũ.
Một template con dựa vào biến global để hiển thị tên website, nhưng biến này chỉ được khai báo trong một lệnh build cục bộ, khiến bản phát hành CI có tiêu đề trống ở toàn bộ trang.
Một chương trình sinh thư mục output từ tên chuyên mục do CMS gửi về nhưng không chuẩn hóa đường dẫn, khiến vài giá trị chứa dấu chéo tạo file ngoài vị trí trang đã dự kiến.
Một nhóm chèn nguyên khối nội dung HTML từ một nhà cung cấp vào vùng template mà không có bước lọc thẻ và thuộc tính, khiến chính sách nội dung của website bị vượt qua khi nguồn thay đổi.
Một thư viện template xử lý biến không tồn tại bằng chuỗi rỗng, khiến file xuất có link ảnh thiếu src mà pipeline vẫn báo thành công thay vì phát hiện thiếu dữ liệu bắt buộc.
Một dự án sử dụng một partial cho footer ở cả website và email, nhưng partial phụ thuộc CSS hiện đại của trang web nên phần cuối thư hiển thị sai trong nhiều ứng dụng email.
Một template email có nút hủy đăng ký được tạo từ biến URL chưa được cung cấp ở một nhóm khách hàng, khiến thư gửi đi có liên kết rỗng dù bước gửi email không phát sinh lỗi.
Một nhóm đưa logic phân quyền và lọc dữ liệu khách hàng trực tiếp vào template render, khiến nhiều đường build dùng chung một template nhưng làm lộ nội dung không đúng nhóm người xem.
Một mẫu trang hội thảo tạo danh sách diễn giả từ dữ liệu sắp xếp không ổn định, khiến mỗi lần build nội dung giữ nguyên nhưng thứ tự HTML thay đổi và gây diff khó kiểm tra.
Một hệ thống đưa nội dung Markdown đã đổi sang HTML qua template autoescape mặc định, khiến người dùng thấy nguyên dấu mở thẻ thay vì tiêu đề và danh sách được trình bày.
Một ứng dụng bỏ autoescape cho toàn bộ template vì muốn hiển thị HTML sinh từ Markdown, khiến các biến khác như tên tác giả và tiêu đề CMS cũng mất cơ chế escape an toàn.
Một template sinh nút điều hướng bằng div và sự kiện click thay vì liên kết hoặc button, khiến bản HTML khi JavaScript lỗi không thể sử dụng bằng bàn phím hay công cụ hỗ trợ.
Một nhóm sử dụng partial cho bảng dữ liệu nhưng tự thêm các thẻ tr khi vòng lặp chưa tạo tbody phù hợp, khiến DOM sau browser parse khác cây node nhóm kiểm thử dự đoán.
Một trang bài viết dùng block template riêng cho metadata mạng xã hội nhưng thiếu điều kiện có ảnh, khiến nhiều trang xuất ra URL ảnh rỗng và ảnh xem trước không xuất hiện.
Một pipeline xuất hàng nghìn trang từ một template có nguồn nội dung khác nhau nhưng không ghi file nguồn vào log lỗi, khiến khi render thất bại nhóm không biết bản ghi CMS nào gây ra.
Một hệ thống render template với dữ liệu thời gian thực tại lúc build và phát hành qua CDN, khiến người dùng xem thông tin tồn kho đã cũ dù trang tĩnh vẫn được phục vụ bình thường.
Một dự án tạo HTML theo nhiều môi trường nhưng đường dẫn tài nguyên được hardcode cho staging trong layout chung, khiến bản production xuất bản thành công mà các file CSS và ảnh đều tải từ máy thử nghiệm.
Một trang tài liệu được viết bằng Markdown và chuyển sang HTML, nhưng trình sinh mã giữ nguyên thẻ heading cấp h1 cho mỗi đoạn nội dung được ghép, khiến cấu trúc tiêu đề của trang sau xuất bản khó theo dõi.
Một website ghép nhiều file Markdown con thành một hướng dẫn hoàn chỉnh, nhưng các liên kết fragment được tạo từ tiêu đề trùng nhau nên người đọc nhấp mục lục lại đến sai phần.
Một file Markdown tham chiếu ảnh bằng đường dẫn tương đối đến thư mục của file nguồn, nhưng hệ thống di chuyển HTML xuất bản sang thư mục khác mà không viết lại URL khiến toàn bộ ảnh không tải được.
Một bài viết có liên kết tương đối tới bài khác bằng phần mở rộng .md, nhưng sau build bài đích chỉ có đường dẫn .html nên người dùng nhấp liên kết gặp trang không tồn tại.
Một trình chuyển đổi Markdown được cấu hình cho phép HTML thô do tác giả nhập, khiến nội dung do người dùng bên ngoài cung cấp có thể chứa các thuộc tính sự kiện không an toàn.
Một hệ thống hiển thị code fence Markdown nhưng bộ chuyển đổi không gắn class hoặc thông tin ngôn ngữ như bộ tô cú pháp kỳ vọng, khiến khối mã mất định dạng ở trang đã phát hành.
Một bài viết có ký tự dấu sao và dấu gạch dưới dùng trong ví dụ kỹ thuật, nhưng Markdown parser diễn giải thành chữ nghiêng và nhấn mạnh khiến người đọc nhận nội dung sai.
Một quy trình chuyển Markdown sang HTML tự sinh mục lục nhưng loại bỏ các tiêu đề quá dài để vừa giao diện, khiến nội dung mục lục không bao gồm những phần người đọc cần truy cập.
Một tài liệu Markdown dùng cú pháp bảng không thuộc chuẩn parser hiện tại nên trang xuất ra các ký tự phân cách thay vì bảng, trong khi biên tập viên xem trước bằng một renderer khác.
Một trang hướng dẫn Markdown chứa các ô checkbox của danh sách tác vụ nhưng khi xuất HTML chúng trở thành những ký tự văn bản bình thường, làm trạng thái hoàn thành không được thể hiện nhất quán.
Một bài hướng dẫn có nhiều chú thích chân trang viết bằng extension của công cụ biên tập, nhưng pipeline production dùng parser không bật extension nên liên kết tới chú thích bị vỡ.
Một trình chuyển đổi tài liệu tự thêm id cho mọi heading dựa trên văn bản, nhưng tiêu đề có dấu tiếng Việt bị chuẩn hóa khác giữa môi trường biên tập và production khiến link neo cũ không còn đúng.
Một nhóm dùng Markdown để tạo email và tin rằng mọi client email đều hiểu cú pháp Markdown trực tiếp, khiến thư gửi đi chỉ hiện dấu gạch đầu dòng và dấu thăng của tiêu đề.
Một template email nhận HTML sinh từ Markdown nhưng không tạo phần văn bản thuần tương ứng, khiến người nhận sử dụng ứng dụng email chỉ hỗ trợ plain text đọc nội dung khó khăn.
Một hệ thống định dạng lại toàn bộ Markdown trước khi render nhưng vô tình thay đổi khoảng trắng đầu dòng trong khối code, khiến ví dụ lệnh Python được xuất bản khác văn bản gốc.
Một dự án tài liệu có các cảnh báo viết bằng cú pháp callout riêng, nhưng trang build bằng một Markdown parser khác không nhận biết nên cảnh báo an toàn trở thành đoạn văn khó nổi bật.
Một website tự động tạo slug bài viết từ tiêu đề Markdown, nhưng biên tập viên sửa tiêu đề sau khi công bố khiến URL cũ bị mất mà hệ thống không tạo redirect tương ứng.
Một pipeline xây dựng trang FAQ từ Markdown front matter và nội dung body, nhưng một số file thiếu trường description khiến trang có metadata rỗng dù văn bản FAQ vẫn hiển thị.
Một hệ thống cho phép tác giả viết đường dẫn ảnh theo cả chữ hoa và chữ thường trong Markdown, nhưng bản production trên filesystem phân biệt hoa thường làm một số ảnh trả lỗi 404.
Một bộ tài liệu dùng đường dẫn liên kết bắt đầu bằng dấu gạch chéo ở Markdown, nhưng được deploy dưới đường dẫn con của website nên các link dẫn về domain root không đúng nơi chứa tài liệu.
Một trang hướng dẫn chứa nhiều hình ảnh trong Markdown mà không có mô tả thay thế, khiến trình đọc màn hình không truyền đạt nội dung trực quan quan trọng sau khi chuyển thành HTML.
Một hệ thống tự sinh alt text bằng cách lấy nguyên tên tệp hình trong Markdown, khiến ảnh minh họa biểu đồ chỉ được đọc dưới dạng chuỗi ký tự kỹ thuật không giải thích dữ liệu.
Một Markdown renderer sinh thẻ a cho liên kết ngoài với target mở tab mới, nhưng không thêm thuộc tính bảo vệ phù hợp nên trang mới có thể tham chiếu tới tab nguồn.
Một dự án xuất bản bài viết từ Markdown có đoạn nhúng iframe HTML thô, nhưng bộ lọc cho phép bất kỳ nguồn nào nên người biên tập có thể chèn website không nằm trong chính sách của tổ chức.
Một hệ thống hỗ trợ nhiều ngôn ngữ dùng cùng một URL slug cho mọi bản dịch Markdown, khiến bản tiếng Anh và tiếng Việt ghi đè file HTML đầu ra trong lúc build.
Một tập tài liệu dùng Markdown với cú pháp trích dẫn nhiều lớp, nhưng công cụ chuyển đổi tự đặt thẻ blockquote không đúng chỗ làm cấu trúc DOM và style của phần trích dẫn thay đổi.
Một trình tạo trang cho phép chèn hình bằng Markdown nhưng không truyền width và height cho phần tử img, khiến layout bị nhảy liên tục khi ảnh lớn tải muộn trên mạng yếu.
Một hệ thống tăng tốc build chỉ kiểm tra thay đổi file Markdown chính mà không theo dõi các file Markdown được include, khiến tác giả cập nhật đoạn dùng chung nhưng HTML không được tái tạo.
Một quy trình hiển thị bản xem trước Markdown dưới domain kiểm thử có tài nguyên tuyệt đối, nhưng bản production đặt CDN khác làm các URL ảnh bị hardcode vào nơi biên tập thay vì nơi phát hành.
Một website có kho hướng dẫn Markdown được tự động nâng cấp parser, sau bản cập nhật cùng mã nguồn lại sinh cây HTML khác khiến snapshot test thất bại và một số liên kết mục lục đổi theo.
Một website lấy bài viết từ CMS qua API để tạo trang tĩnh, nhưng một bản ghi đã bị rút quyền xuất bản vẫn được đưa vào danh sách build do pipeline chỉ kiểm tra ngày tạo chứ không kiểm tra trạng thái phát hành.
Một nhóm biên tập nhập bài trên CMS bằng trình soạn rich text, nhưng trường nội dung được xuất dưới dạng JSON node thay vì chuỗi HTML và template hiển thị nguyên cấu trúc dữ liệu cho người đọc.
Một CMS cho phép trường tiêu đề bị bỏ trống khi lưu bản nháp, nhưng trình xuất bản dùng tiêu đề này cho cả h1 và thẻ title mà không kiểm tra nên một số trang sản xuất không có tên rõ ràng.
Một bài viết CMS sử dụng ảnh có bản gốc và nhiều kích thước tối ưu, nhưng pipeline luôn lấy bản gốc vài megabyte cho ảnh thumbnail khiến trang danh mục tải chậm trên mạng di động.
Một tài nguyên ảnh trong CMS đã bị thay thế bằng phiên bản mới nhưng HTML cũ vẫn tham chiếu URL của bản trước, khiến trang sau khi phát hành hiển thị ảnh không khớp phần mô tả đã sửa.
Một người biên tập xóa một hình khỏi thư viện CMS nhưng các bài viết đã xuất bản vẫn tham chiếu asset đó, khiến trình duyệt hiện ảnh lỗi mà công cụ kiểm tra nội dung không phát hiện.
Một website tự lấy trường alt từ CMS nhưng nhiều ảnh sản phẩm chỉ có mã tệp tự động, khiến nội dung quan trọng với người đọc màn hình không có mô tả hữu ích sau khi xuất HTML.
Một CMS cho phép người viết tạo thẻ liên kết trong rich text bằng URL tùy ý, nhưng renderer không kiểm tra giao thức đích khiến các trang xuất bản chứa những liên kết có khả năng không an toàn.
Một hệ thống phân phối nội dung nhiều ngôn ngữ từ CMS nhưng bản tiếng Pháp của vài bài chưa được duyệt, khiến pipeline chọn dữ liệu ngôn ngữ mặc định mà không thể hiện sự thiếu bản dịch.
Một website tạo hreflang cho các trang dịch từ ID nội dung CMS nhưng một vài ngôn ngữ có slug khác nhau, khiến metadata bản dịch trỏ đến URL không tồn tại sau khi xuất bản.
Một biên tập viên đổi slug của bài đã có lượt truy cập lớn, nhưng CMS chỉ tạo trang mới mà không chuyển hướng từ URL cũ, khiến các liên kết chia sẻ và kết quả tìm kiếm dẫn tới lỗi 404.
Một CMS trả nội dung danh mục theo từng trang, nhưng pipeline build chỉ lấy kết quả page đầu tiên, khiến nhiều trang bài viết mới không xuất hiện trên website dù các bản ghi vẫn tồn tại.
Một API CMS giới hạn tốc độ yêu cầu nhưng job build gọi hàng trăm trang đồng thời không có retry phù hợp, khiến một số trang bị bỏ qua khi nhận phản hồi giới hạn tải.
Một CMS trả dữ liệu được sắp xếp theo lần sửa gần nhất, nhưng pipeline lấy nhiều trang bằng offset trong lúc biên tập viên thay đổi bài, khiến một số bản ghi bị lặp hoặc thiếu trong lần build.
Một trang sự kiện trong CMS có múi giờ địa phương nhưng hệ thống build diễn giải ngày giờ theo máy CI, khiến giờ bắt đầu sự kiện sau xuất bản lệch vài tiếng so với thông tin người tổ chức nhập.
Một CMS cho phép đặt lịch công bố bài vào thời điểm tương lai, nhưng bộ sinh trang chỉ chạy một lần khi deploy, khiến nội dung không tự xuất hiện đúng thời gian đã hẹn khi không có build mới.
Một bộ biên tập có trạng thái bản nháp và bản đã duyệt, nhưng đường preview dùng cùng endpoint với production và vô tình đưa bài nháp vào sitemap công khai của website.
Một website cần hiển thị thay đổi nội dung trong bản preview trước khi xuất bản, nhưng CDN cache theo URL mà không phân biệt preview token nên người duyệt vẫn nhìn thấy phiên bản đã phát hành cũ.
Một trình tạo HTML lưu thông tin tác giả từ CMS như chuỗi tự do, nhưng template tự bọc nó trong thẻ liên kết hồ sơ dù nhiều tác giả chưa có trang hồ sơ hợp lệ.
Một hệ thống CMS có trường nội dung được đánh dấu trusted HTML, nhưng một số bài do đối tác nhập không qua bước lọc, khiến mức tin cậy của các nguồn nội dung bị trộn lẫn trong bước render.
Một biểu mẫu quản trị cho biên tập viên sửa metadata SEO ở CMS nhưng không giới hạn độ dài hoặc kiểm tra văn bản rỗng, khiến các trang xuất ra có mô tả trùng hoặc thiếu thông tin.
Một website lấy menu điều hướng từ một cây mục trong CMS, nhưng một vòng tham chiếu do dữ liệu sai khiến hàm render đệ quy không dừng và job build thất bại.
Một CMS cho phép sắp thứ tự các khối nội dung của landing page bằng số, nhưng nhiều khối dùng cùng chỉ số nên lần xuất HTML khác nhau giữa các lần build dù không có thay đổi dữ liệu.
Một website tạo URL chính tắc từ trường canonical của CMS nhưng biên tập viên nhập đường dẫn thuộc môi trường staging, khiến phiên bản production báo cho máy tìm kiếm địa chỉ không đúng.
Một pipeline build lưu token truy cập CMS trong thông báo lỗi khi một request thất bại, khiến khóa nội bộ xuất hiện trong log CI mà nhiều thành viên dự án có thể đọc.
Một hệ thống nhận webhook từ CMS để kích hoạt build nhưng không xác minh nguồn gửi, khiến bất kỳ yêu cầu HTTP có cấu trúc tương tự cũng có thể kích hoạt quy trình xuất bản.
Một CMS gửi nhiều webhook cho cùng một lần chỉnh sửa và hệ thống chạy nhiều job build đồng thời, khiến phiên bản HTML cũ có thể ghi đè bản mới khi job hoàn tất sai thứ tự.
Một hệ thống chuyển schema CMS từ trường image_url sang object asset có nhiều biến thể, nhưng template cũ vẫn giả định trường chuỗi nên các trang mới mất hình dù dữ liệu API không báo lỗi.
Một trang hỏi đáp đọc nội dung CMS theo quyền truy cập của người dùng quản trị khi build, khiến các phần nội dung chỉ dành cho nội bộ bị xuất ra website công khai mà không kiểm soát cấp bản ghi.
Một dự án dùng CMS headless và build trang tĩnh khi dữ liệu thay đổi, nhưng không có quan hệ phụ thuộc giữa một khối nội dung dùng chung và các trang tiêu thụ nó nên nhiều trang không được rebuild khi khối thay đổi.
Một lập trình viên dùng Emmet để mở rộng chuỗi viết tắt tạo danh sách điều hướng, nhưng thao tác mở rộng được gọi trong vùng chọn sai khiến cấu trúc ul và li được chèn vào bên trong thuộc tính của thẻ đang sửa.
Một nhóm mới dùng Emmet để nhân nhanh nhiều thẻ card, nhưng kết quả lặp cùng một id trên tất cả các card khiến liên kết đến vị trí và nhãn của các điều khiển hoạt động sai.
Một template sản phẩm được tạo từ viết tắt Emmet với toàn bộ thẻ div, sau đó biên tập viên cần trang dễ tiếp cận hơn nhưng cấu trúc được sinh không có heading hay landmark ngữ nghĩa phù hợp.
Một developer dùng Emmet để tạo nhiều ô input trong form mà chỉ thay placeholder, khiến các ô không có nhãn liên kết rõ ràng và công cụ kiểm tra accessibility cảnh báo khi chạy CI.
Một đoạn Emmet sinh bảng dữ liệu với những ô td ở hàng đầu tiên, nhưng hàng đó thực chất là tiêu đề cột nên người đọc màn hình không nhận được cấu trúc header của bảng.
Một trang profile dùng Emmet để tạo danh sách bài viết với nội dung giả lập, nhưng developer quên thay ảnh placeholder và alt text trước khi merge khiến bản production hiển thị dữ liệu mẫu.
Một snippet Emmet tạo cùng tên class cho hai thành phần có cấu trúc khác nhau, khiến CSS từ một trang khác tác động nhầm sau khi các phần được gộp vào một layout chung.
Một nhóm dùng toán tử nhân của Emmet để tạo mười liên kết nhưng không bổ sung href phù hợp, khiến nhiều mục điều hướng nhìn giống liên kết mà người dùng không thể kích hoạt.
Một dự án dùng Emmet trong tệp HTML nhưng editor lại chạy chế độ nhận diện cú pháp JSX, khiến một số viết tắt mở rộng khác mong đợi và tạo cấu trúc thuộc tính sai.
Một developer lưu custom Emmet snippets ở máy cá nhân để tạo cấu trúc email, nhưng không chia sẻ cấu hình cho nhóm nên cùng một viết tắt sinh ra hai mẫu HTML khác nhau.
Một nhóm xem Emmet như trình kiểm tra HTML rồi mặc định mã được mở rộng luôn đúng chuẩn, khiến các thẻ lồng sai ngữ nghĩa không được rà soát trước khi xuất bản.
Một developer dùng Emmet để tạo form nhiều trường và sinh id bằng quy tắc đánh số, nhưng khi copy thêm một khối khác số thứ tự khởi đầu bị trùng làm label trỏ tới sai input.
Một dự án lớn thống nhất chạy Prettier để định dạng HTML khi commit, nhưng một thành viên dùng phiên bản formatter khác khiến cùng tệp liên tục thay đổi xuống dòng sau mỗi lượt chỉnh sửa.
Một hệ thống định dạng HTML đầu ra sau khi sinh từ template rồi so sánh file với snapshot, nhưng snapshot được chụp trước bước Prettier nên mọi lần build đều xuất diff chỉ do whitespace.
Một trang HTML do template sinh ra chứa các đoạn pre và code cần giữ khoảng trắng, khiến nhóm lo ngại khi dùng Prettier trên tệp và phải phân biệt định dạng mã nguồn với hành vi trình duyệt.
Một đội viết template trong cú pháp của engine chưa có parser tương thích với Prettier và cố format như HTML thuần, khiến các tag điều khiển template bị tách sai hoặc tạo lỗi cú pháp khi render.
Một file HTML của email chứa nhiều biểu thức điều kiện đặc thù của hệ thống gửi thư, nhưng rule định dạng chung của dự án thay đổi khoảng trắng trong vị trí mà bộ xử lý email phân tích nhạy cảm.
Một developer sửa HTML bằng tay sau khi Prettier chạy, rồi commit mà không định dạng lại, khiến CI kiểm tra format thất bại dù trang vẫn hiển thị bình thường trong trình duyệt.
Một nhóm cấu hình tabWidth và printWidth khác nhau giữa editor và command line, khiến sau khi mở cùng tài liệu ở hai môi trường kết quả format không nhất quán và tạo nhiều thay đổi không liên quan.
Một dự án chạy Prettier theo mặc định trên tất cả file trong repository nhưng chưa định nghĩa ignore cho thư mục chứa HTML sinh ra, khiến mỗi lần build có hàng nghìn thay đổi không cần review.
Một thành viên thêm đoạn HTML có cú pháp sai rồi cho rằng Prettier sẽ tự sửa cấu trúc; formatter báo parse error và pipeline không tạo bản phát hành dù browser có thể tự phục hồi khi tải trang.
Một template chứa khối văn bản cần giữ nguyên cách xuống dòng để hiển thị ví dụ trong pre, nhưng nhóm tự xóa whitespace trên HTML đã xuất sau bước format và làm nội dung ví dụ thay đổi.
Một website có cùng file HTML được chỉnh bằng VS Code với Emmet và lưu qua Prettier tự động, nhưng snippet mới sinh bị format ngay khiến người viết khó phân biệt lỗi của bước mở rộng và lỗi của template.
Một nhóm có hai plugin Prettier cùng nhận xử lý một định dạng template mở rộng và kết quả format phụ thuộc cách plugin được nạp, khiến tệp của người này khác output trên CI.
Một project dùng Prettier check trong pre-commit nhưng chưa khóa phiên bản thư viện và plugin, khiến lần cài mới tạo kết quả định dạng khác dù mã nguồn không đổi.
Một CMS export HTML dạng một dòng và nhóm chạy formatter trước khi so sánh nội dung, nhưng formatter không loại bỏ các thuộc tính nguy hiểm nên bản HTML trông đẹp hơn vẫn không đủ điều kiện phát hành.
Một developer sửa tùy ý thứ tự thuộc tính sau bước Prettier rồi tưởng công cụ sẽ xác minh đường dẫn và thuộc tính ảnh, khiến những link lỗi và ảnh thiếu alt vẫn đi qua quy trình format.
Một dự án dùng Emmet sinh danh sách card từ bản phác thảo giao diện rồi đưa trực tiếp vào template production, nhưng không chuyển nội dung mẫu thành biến dữ liệu nên mọi trang xuất cùng sản phẩm giả.
Một nhóm đặt quy tắc Prettier riêng cho HTML email do hệ thống gửi thư yêu cầu cấu trúc đặc biệt, nhưng job CI chỉ kiểm tra cấu hình website thông thường khiến thư vẫn lỗi format ở bước gửi.
Một thư viện snippets Emmet dùng các thẻ được xem là trình bày thuần túy trong giao diện cũ, nhưng dự án mới cần truy cập bàn phím và trình đọc màn hình nên phần mã được sinh phải được kiểm tra ngữ nghĩa riêng.
Một website build thành công và trình duyệt vẫn hiển thị được trang có thẻ lồng sai, nhưng công cụ kiểm tra HTML phát hiện nhiều lỗi cấu trúc mà parser đã tự sửa và khiến cây DOM khác mã nguồn mong đợi.
Một pipeline sinh biểu mẫu từ nhiều partial nhưng hai khối độc lập cùng tạo một id cho input, khiến kiểm tra cấu trúc sau build phải phát hiện xung đột trước khi người dùng gặp lỗi nhãn form.
Một trang báo cáo HTML được build từ dữ liệu CMS có một form lồng bên trong form khác, khiến trình duyệt xử lý cấu trúc không như template và công cụ validation báo markup không hợp lệ.
Một trình kiểm tra liên kết trong CI chỉ quét href tuyệt đối mà bỏ qua các đường dẫn tương đối được sinh từ Markdown, khiến nhiều liên kết nội bộ 404 vẫn lọt vào bản phát hành.
Một website có hàng nghìn bài và các link nội bộ thay đổi theo slug, nhưng bước link checking chỉ chạy trên trang chủ nên các liên kết trong trang bài cũ bị hỏng mà không ai phát hiện.
Một pipeline kiểm tra liên kết gửi request HEAD tới mọi URL bên ngoài, nhưng một số server trả lỗi cho HEAD dù GET vẫn hoạt động, khiến hàng loạt cảnh báo sai làm chặn phát hành.
Một bộ kiểm tra link chạy đồng thời quá nhiều request tới website đối tác rồi bị rate limit, khiến CI báo hàng trăm broken links dù địa chỉ vẫn hợp lệ và cần cơ chế giới hạn cùng thử lại phù hợp.
Một trang nội bộ trong website yêu cầu xác thực nhưng crawler link checker không có quyền truy cập, khiến đường dẫn hoạt động với người dùng hợp lệ vẫn bị đánh dấu hỏng và gây nhiều lỗi giả.
Một bộ kiểm tra trang tĩnh chỉ xác minh mã HTTP 200 của URL đích nhưng không phát hiện server trả trang lỗi tùy biến với status 200, khiến các link mất nội dung vẫn được coi là hợp lệ.
Một dự án lưu đường dẫn fragment như trang.html#billing trong mục lục, nhưng công cụ kiểm tra chỉ xác minh trang.html tồn tại nên không phát hiện phần tử có id billing đã bị xóa.
Một script sinh thẻ img từ dữ liệu CMS nhưng một số ảnh không có alt, khiến audit accessibility tự động báo lỗi mặc dù ảnh vẫn hiển thị được trên màn hình thông thường.
Một website chạy công cụ kiểm tra accessibility tự động và không thấy lỗi nào, nhưng thao tác mở menu bằng bàn phím vẫn không dùng được vì chức năng điều khiển cần được thử nghiệm thủ công.
Một trang có nút chỉ chứa icon và đã vượt qua bước validate HTML syntax, nhưng trình đọc màn hình không xác định được tên chức năng vì nút thiếu accessible name.
Một trang tài liệu sử dụng màu để phân biệt trạng thái câu trả lời đúng và sai, nhưng kiểm tra semantic HTML không phát hiện việc thiếu diễn giải bằng văn bản cho người không phân biệt màu.
Một ứng dụng tạo bảng kết quả bằng template và thẻ th nhưng không khai báo quan hệ heading phức tạp, khiến công cụ kiểm tra tự động cần kết hợp đánh giá thủ công về cách người đọc màn hình di chuyển trong bảng.
Một biểu mẫu CMS có thông báo lỗi xuất hiện sau khi gửi nhưng không đưa focus tới vị trí phù hợp, khiến người dùng bàn phím khó tìm trường sai dù HTML được sinh không có lỗi cú pháp.
Một trang tạo nội dung với các mục heading nhảy từ h1 thẳng đến h4 chỉ vì style, khiến kiểm tra accessibility phải đánh giá cấu trúc tiêu đề thay vì chỉ kiểm tra chữ có hiển thị đậm hay không.
Một công cụ kiểm tra tự động thấy mọi ảnh đều có thuộc tính alt nhưng không phát hiện nhiều ảnh infographic được mô tả chỉ bằng chữ ảnh minh họa, khiến đánh giá nội dung thay thế vẫn cần con người.
Một workflow CI kiểm tra định dạng bằng Prettier, cú pháp bằng HTML validator và accessibility bằng công cụ khác nhưng chỉ báo một trạng thái pass chung, khiến nhóm không xác định được loại lỗi nào cần sửa khi thất bại.
Một trang được build đúng trong môi trường dev nhưng script kiểm tra chạy trước khi hệ thống sinh xong toàn bộ file, khiến kiểm tra liên kết và sitemap báo nhiều lỗi giả từ các trang chưa kịp tạo.
Một quy trình phát hành website lên CDN tải file HTML mới trước các asset đã đổi tên theo hash, khiến người dùng ở thời điểm chuyển đổi nhận trang tham chiếu CSS và JavaScript chưa có trên server.
Một hệ thống dùng đường dẫn asset không có version nhưng CDN giữ CSS cũ sau khi HTML mới được phát hành, khiến trang hiển thị lỗi bố cục chỉ ở một số vùng và cần kiểm soát chính sách cache.
Một nhóm chỉ kiểm tra trang chủ sau deploy mà không thử truy cập trực tiếp URL bài viết, khiến cấu hình fallback của host chuyển mọi đường dẫn sâu sang trang 404 khi người dùng mở link được chia sẻ.
Một website xuất bản cả sitemap và robots.txt từ hệ thống build, nhưng cấu hình staging bị sao chép sang production khiến nhiều trang hợp lệ không được máy tìm kiếm thu thập.
Một quy trình triển khai tự động ghi đè trang production ngay khi build xong mà không lưu artifact cũ, khiến sự cố accessibility nghiêm trọng sau phát hành không có cách rollback nhanh và đáng tin.
Một hệ thống HTML email được kiểm tra trên trình duyệt desktop nhưng không thử bằng công cụ xem trước email client, khiến một số ứng dụng thư loại bỏ style quan trọng và bố cục lời mời bị vỡ.
Một bản tin email dùng các nguồn ảnh bên ngoài làm nội dung chính mà không có alt và bản plain text, khiến người nhận chặn ảnh mặc định không thể đọc thông điệp hoặc nút hành động.
Một email marketing được sinh từ template CMS nhưng liên kết hủy đăng ký chỉ được gắn vào một biến thể ngôn ngữ, khiến nhóm phát hiện thiếu link bắt buộc sau khi một số thư đã được gửi.
Một pipeline gửi HTML email mới thay đổi thứ tự thuộc tính và CSS nhưng chỉ test cấu trúc HTML, khiến những lỗi rendering đặc thù của Outlook và ứng dụng thư di động không được phát hiện trước khi phát hành.
Một website được xuất từ template và Markdown nhưng job CI chỉ kiểm tra tệp nguồn mà không kiểm tra HTML đã render, khiến lỗi do dữ liệu CMS, thao tác include và đường dẫn tương đối vẫn xuất hiện ở artifact được phát hành.
