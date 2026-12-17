Một startup có 80 nghìn người dùng hằng ngày nhưng dự báo tăng gấp mười trong sáu tháng, nhóm kỹ thuật muốn chọn cơ sở dữ liệu trước khi làm rõ mục tiêu, bạn sẽ xác định yêu cầu chức năng, phi chức năng và giả định tải nào để dẫn dắt thiết kế hệ thống?
Một hệ thống có 2 triệu người dùng đăng ký và trung bình 15% hoạt động trong ngày, mỗi người thực hiện 20 lần đọc và 2 lần ghi, bạn lập mô hình RPS trung bình, giờ cao điểm và dự phòng công suất ra sao?
Một dịch vụ nhận 4 nghìn yêu cầu mỗi giây trong giờ cao điểm nhưng độ trễ p99 phải dưới 250 mili giây, bạn xác định ngân sách độ trễ cho API gateway, cache, database và gọi dịch vụ phụ thuộc như thế nào?
Một doanh nghiệp có ngân sách vận hành 3 nghìn USD mỗi tháng và yêu cầu sẵn sàng 99,95%, bạn thương lượng ranh giới chức năng, độ trễ và khả năng chịu lỗi trước khi chọn kiến trúc như thế nào?
Một sản phẩm phục vụ người dùng tại ba khu vực địa lý có thời gian phản hồi khác nhau, nhưng dữ liệu phải được lưu tại quốc gia phát sinh, bạn thiết kế ranh giới dữ liệu, định tuyến và replication phù hợp như thế nào?
Một đội thiết kế API tạo tài nguyên mà client có thể gửi lại sau timeout, nhưng mỗi lần retry tạo một bản ghi mới, bạn thiết kế hợp đồng request, khóa idempotency và phản hồi khi trùng thao tác ra sao?
Một hệ thống phục vụ danh sách hàng triệu bản ghi theo phân trang offset, khi dữ liệu mới liên tục được thêm thì trang sau chứa bản ghi lặp, bạn thiết kế cursor và điều kiện sắp xếp ổn định như thế nào?
Một API có thể trả nhiều trạng thái xử lý bất đồng bộ nhưng client mong mọi lệnh kết thúc ngay, bạn thiết kế tài nguyên tác vụ, polling hoặc event callback và cách biểu diễn thất bại như thế nào?
Một dịch vụ nhỏ muốn dùng một cơ sở dữ liệu quan hệ cho mọi loại dữ liệu, nhưng phần tìm kiếm văn bản và dữ liệu thời gian thực bắt đầu nghẽn, bạn xác định dấu hiệu cần chuyên biệt hóa thành phần lưu trữ ra sao?
Một hệ thống cần truy vết mỗi thao tác qua API gateway, queue và ba dịch vụ, nhưng log hiện chỉ có thời điểm và thông báo rời rạc, bạn thiết kế request ID, trace và metric để điều tra lỗi như thế nào?
Một đội chỉ benchmark RPS trên request đơn giản còn quy trình nghiệp vụ phải gọi nhiều dịch vụ và cập nhật hai bảng, bạn tổ chức load test đại diện cho hỗn hợp đọc/ghi và tỉ lệ lỗi ra sao?
Một hệ thống muốn bảo đảm không mất dữ liệu khi mất một vùng triển khai nhưng ngân sách dự phòng bị giới hạn, bạn xác định RPO, RTO và loại dữ liệu cần đồng bộ mạnh trước khi chọn kiến trúc như thế nào?
Một dịch vụ chịu đột biến truy cập gấp hai mươi trong 30 giây do chiến dịch marketing nhưng máy chủ chỉ tự mở rộng sau vài phút, bạn thiết kế buffer, giới hạn tải và mức suy giảm chức năng ra sao?
Một cơ sở dữ liệu đã phân shard theo user ID nhưng một khách hàng doanh nghiệp chiếm 40% truy cập và tạo hot partition, bạn cân nhắc thiết kế khóa phân vùng và chiến lược cân bằng lại như thế nào?
Một ứng dụng muốn dùng cache cho mọi truy vấn nhưng chính sách đổi dữ liệu không xác định, bạn phân loại dữ liệu được chấp nhận stale và thiết kế invalidation, TTL, metrics hit rate như thế nào?
Một hệ thống có người dùng doanh nghiệp trả phí và người dùng miễn phí cùng chia sẻ tài nguyên, khi tải tăng người dùng miễn phí chiếm hết hàng đợi, bạn thiết kế quota và phân bổ tài nguyên công bằng như thế nào?
Một tổ chức cần lưu nhật ký thao tác 90 ngày nhưng dữ liệu gốc chỉ được giữ 30 ngày theo chính sách, bạn thiết kế lifecycle, retention và truy vấn kiểm toán mà không giữ thông tin vượt phạm vi ra sao?
Một backend có dữ liệu yêu cầu nhất quán mạnh khi thanh toán nhưng chấp nhận trễ vài giây với số lượt xem, bạn phân biệt consistency theo từng luồng nghiệp vụ và hệ quả lên API như thế nào?
Một nhóm muốn đổi từ monolith sang microservices khi mới có năm kỹ sư và 500 request mỗi giây, bạn lập tiêu chí đánh giá chi phí phát triển, ranh giới dữ liệu và lợi ích thật trước khi chia dịch vụ như thế nào?
Một hệ thống vận hành theo hợp đồng SLO nhưng nhóm chỉ báo uptime khi có sự cố, bạn thiết kế chỉ số availability, error budget và chính sách phát hành dựa trên rủi ro như thế nào?
Một dịch vụ rút gọn URL mới dự kiến nhận 200 nghìn liên kết mới mỗi ngày và gấp 150 lần số lượt chuyển hướng, bạn ước lượng QPS đọc/ghi, dung lượng lưu trữ ba năm và mức cache cần thiết ra sao?
Một hệ thống rút gọn URL phải trả chuyển hướng trong 50 mili giây ở p95 cho người dùng toàn cầu, bạn thiết kế tuyến request qua CDN, edge cache và nơi lưu mapping như thế nào?
Một khách hàng tạo cùng URL dài hàng trăm lần nhưng muốn có mã ngắn riêng cho mỗi chiến dịch, bạn thiết kế hợp đồng tạo link và khóa duy nhất phù hợp với quyền sở hữu liên kết như thế nào?
Một hệ thống tạo mã rút gọn theo bộ đếm toàn cục rồi triển khai tại ba vùng, các instance cùng yêu cầu mã mới và có nguy cơ trùng, bạn thiết kế chiến lược sinh ID với điều kiện uniqueness và độ trễ như thế nào?
Một dịch vụ dùng mã ngắn ngẫu nhiên sáu ký tự và dự kiến đạt một tỷ liên kết, bạn ước lượng không gian mã, xác suất collision và thời điểm cần kéo dài mã như thế nào?
Một trang tạo mã ngắn được phép tùy chỉnh bằng tên thương hiệu, nhưng nhiều người cùng chọn một alias, bạn thiết kế uniqueness constraint, xử lý tranh chấp và phản hồi API như thế nào?
Một liên kết đã được tạo trước nhưng khách hàng muốn đổi URL đích mà không đổi mã ngắn, trong khi edge cache vẫn giữ mapping cũ, bạn thiết kế versioning và chiến lược cache invalidation như thế nào?
Một liên kết được cấu hình hết hạn lúc 23 giờ theo múi giờ khách hàng nhưng máy chủ ở UTC, bạn thiết kế kiểu dữ liệu thời gian và quy tắc kiểm tra hết hạn nhất quán giữa các vùng ra sao?
Một khách hàng muốn đặt mật khẩu cho link rút gọn, nhưng luồng redirect đang được cache công khai ở CDN, bạn tách kiểm tra quyền khỏi chuyển hướng cacheable như thế nào?
Một hệ thống rút gọn URL phục vụ cả liên kết công khai và liên kết nội bộ của công ty, nhưng mã có thể đoán tuần tự, bạn đánh giá mô hình đe dọa, quyền truy cập và điều kiện không để lộ link riêng như thế nào?
Một dịch vụ đang dùng HTTP 301 cho mọi redirect, sau khi khách hàng đổi đích một số trình duyệt vẫn dùng kết quả cũ, bạn bảo vệ lựa chọn trạng thái redirect, TTL và hợp đồng chỉnh sửa như thế nào?
Một chiến dịch quảng cáo tạo link có tham số UTM, nhưng quá trình canonicalization của hệ thống xóa nhầm tham số cần theo dõi, bạn thiết kế xử lý URL đích và quy tắc giữ ngữ nghĩa như thế nào?
Một hệ thống cần chặn link dẫn đến domain độc hại mà không làm tăng đáng kể độ trễ redirect, bạn xác định vị trí quét an toàn, thời điểm kiểm tra lại và cách xử lý link đã phát hành như thế nào?
Một dịch vụ URL shortener nhận hàng nghìn lần tạo link từ bot trong một phút và cơ sở dữ liệu bị cạn kết nối, bạn thiết kế rate limiting, phát hiện lạm dụng và cách bảo vệ người dùng hợp lệ ra sao?
Một link của người nổi tiếng bất ngờ nhận 80 nghìn lượt truy cập mỗi giây, khiến một key cache và một shard database thành điểm nóng, bạn thiết kế nhiều cấp cache và cách tránh truy vấn đồng loạt khi hết hạn ra sao?
Một cơ sở dữ liệu mapping của URL shortener chứa một tỷ record nhưng 99% redirect chỉ vào 1% link gần đây, bạn đánh giá phân tầng storage, cache và chính sách hết hạn liên kết theo mô hình truy cập như thế nào?
Một trang redirect không tìm thấy mapping và từng request đều truy vấn cơ sở dữ liệu, khiến mã không tồn tại được bot thử liên tục, bạn thiết kế negative caching và giới hạn lỗi phù hợp như thế nào?
Một doanh nghiệp muốn xem click analytics gần thời gian thực theo link, nguồn truy cập và quốc gia, nhưng redirect phải luôn nhanh, bạn thiết kế đường sự kiện không đồng bộ và giải quyết chậm trễ dữ liệu như thế nào?
Một hệ thống đếm click trực tiếp trong bản ghi mapping dẫn tới tranh chấp khi một link được chia sẻ rộng, bạn thiết kế đường ghi thống kê và cách tổng hợp số đếm chấp nhận sai số ra sao?
Một khách hàng yêu cầu xóa liên kết và lịch sử truy cập theo quy định riêng tư, nhưng dữ liệu đang nằm ở cache, event stream và kho báo cáo, bạn thiết kế quy trình xóa có kiểm chứng như thế nào?
Một hệ thống redirect từ ba region đọc mapping từ bản sao eventual consistency, link vừa tạo tại region A đôi khi chưa truy cập được ở region B, bạn xác định trải nghiệm chấp nhận được và chiến lược read-after-write như thế nào?
Một dịch vụ cho phép alias theo tên miền riêng của khách hàng, nhưng cùng alias được dùng ở hai domain khác nhau, bạn thiết kế khóa dữ liệu và routing để bảo đảm tenant isolation như thế nào?
Một khách hàng hết quyền sở hữu tên miền custom nhưng liên kết cũ vẫn trỏ vào dữ liệu tài khoản, bạn thiết kế xác thực domain ownership, quy trình thu hồi và tránh chiếm dụng alias như thế nào?
Một hệ thống rút gọn URL ghi log toàn bộ IP và query string vì phục vụ analytics, nhưng yêu cầu riêng tư thay đổi, bạn thiết kế mức dữ liệu tối thiểu và cách giữ thống kê hữu ích như thế nào?
Một công ty chỉ có hai kỹ sư phải vận hành URL shortener với 5 triệu redirect mỗi ngày, bạn so sánh triển khai managed database cùng CDN với hệ thống phân tán tự quản về chi phí và độ tin cậy như thế nào?
Một dịch vụ URL shortener có SLO chuyển hướng 99,99% nhưng bảng thống kê click đang lỗi, bạn thiết kế chế độ suy giảm chức năng để ưu tiên redirect mà vẫn theo dõi backlog analytics như thế nào?
Một nền tảng nhắn tin có 500 nghìn người dùng hoạt động mỗi ngày, trung bình 40 tin nhắn mỗi người và giờ cao điểm gấp sáu, bạn ước lượng message throughput, fanout và nhu cầu lưu trữ trong một năm như thế nào?
Một ứng dụng nhắn tin một-một chạy trên WebSocket nhưng người nhận chuyển từ Wi-Fi sang mạng di động và mất kết nối giữa lúc gửi, bạn thiết kế reconnect, resume và hợp đồng xác nhận nhận tin như thế nào?
Một ứng dụng nhắn tin hiển thị tin đã gửi thành công ngay khi client ghi vào socket, nhưng server chưa lưu vào storage và bị restart, bạn xác định mốc xác nhận bền vững cùng trạng thái hiển thị như thế nào?
Một ứng dụng nhắn tin có client tự retry sau timeout, khiến cùng một tin xuất hiện hai lần trong hội thoại, bạn thiết kế client message ID, idempotent write và cơ chế khử trùng lặp như thế nào?
Hai thiết bị cùng gửi tin vào một cuộc hội thoại trong vài mili giây và mỗi thiết bị thấy thứ tự khác nhau, bạn xác định ordering guarantee theo conversation và chiến lược cấp sequence number ra sao?
Một nhóm nhắn tin có 100 nghìn thành viên được gửi tin cùng lúc, nếu ghi một bản sao cho từng thành viên thì hàng đợi bị quá tải, bạn đánh giá fanout-on-write, fanout-on-read và trường hợp kết hợp như thế nào?
Một hệ thống dùng một shard theo conversation ID nhưng phòng chat nổi tiếng nhận 20 nghìn tin mỗi giây, bạn xác định hotspot và cách phân vùng mà vẫn giữ yêu cầu thứ tự của từng hội thoại như thế nào?
Một ứng dụng nhắn tin muốn hỗ trợ gửi tin khi offline và đồng bộ khi kết nối lại từ nhiều thiết bị, bạn thiết kế cursor, delta sync và điều kiện phát lại tin đã được xác nhận như thế nào?
Một ứng dụng hiển thị trạng thái đã giao đến và đã đọc, nhưng thông báo từ hai thiết bị đến khác thứ tự, bạn thiết kế dữ liệu read cursor và quy tắc không làm lùi trạng thái như thế nào?
Một hệ thống hiển thị dấu ba chấm đang nhập cho nhiều người trong nhóm và sự kiện có thể mất mà không ảnh hưởng dữ liệu chính, bạn xác định giao thức tạm thời, TTL và ngân sách lưu lượng như thế nào?
Một dịch vụ presence cập nhật online/offline từ nhiều thiết bị và mạng chập chờn, người dùng bị hiển thị offline nhầm, bạn thiết kế heartbeat, session lease và độ trễ hiển thị chấp nhận được ra sao?
Một ứng dụng muốn tải lịch sử hàng triệu tin nhắn theo trang mà vẫn cho phép tin mới đến liên tục, bạn thiết kế sort key, cursor pagination và cách tránh lặp hoặc mất tin trong lịch sử như thế nào?
Một hệ thống lưu tin nhắn theo thời gian nhưng người dùng được phép sửa nội dung trong 15 phút, bạn thiết kế version, audit record và cách đồng bộ trạng thái sửa trên nhiều thiết bị như thế nào?
Một người dùng xóa tin nhắn cho mọi người sau khi tin đã được push tới thiết bị ngoại tuyến, bạn thiết kế tombstone, thứ tự cập nhật và retention để tránh tin cũ xuất hiện lại như thế nào?
Một ứng dụng gửi ảnh và video trong tin nhắn với kích thước tối đa 200 MB, nhưng service nhắn tin đang nhận toàn bộ file trực tiếp, bạn thiết kế đường tải lên, object storage và quyền truy cập attachment như thế nào?
Một tin nhắn có attachment được gửi trước khi upload hoàn tất và người nhận bấm mở gặp lỗi, bạn thiết kế trạng thái attachment và luồng commit message để giữ trải nghiệm nhất quán như thế nào?
Một nền tảng yêu cầu mã hóa đầu cuối cho nội dung nhưng đồng thời muốn tìm kiếm văn bản trên server, bạn phân tích xung đột giữa chức năng, quyền riêng tư và cách thay đổi kỳ vọng sản phẩm như thế nào?
Một hệ thống nhắn tin phải phát push notification cho người dùng offline nhưng tránh gửi thông báo lặp từ hàng đợi at-least-once, bạn thiết kế khóa khử trùng lặp và mức bảo đảm gửi ra sao?
Một cuộc trò chuyện nhận tin lúc người dùng đang mở ứng dụng, đồng thời push gateway cũng gửi notification gây phiền, bạn thiết kế phối hợp session presence, trạng thái foreground và độ trễ sự kiện như thế nào?
Một hệ thống quản lý hàng triệu kết nối WebSocket nhưng load balancer đang chuyển mỗi request sang node ngẫu nhiên, bạn thiết kế connection ownership, routing và phân phối sự kiện đến node đúng như thế nào?
Một node WebSocket chết làm mất 100 nghìn kết nối đang hoạt động, bạn thiết kế reconnect storm handling, jitter và khôi phục dữ liệu chưa xác nhận như thế nào?
Một ứng dụng nhắn tin có 30 triệu hội thoại nhưng 95% ít hoạt động, bạn thiết kế khóa phân vùng và phân tầng storage để đọc hội thoại gần đây nhanh mà không trả phí RAM cho mọi cuộc trò chuyện như thế nào?
Một hệ thống chat doanh nghiệp có chính sách lưu 7 năm nhưng người dùng cá nhân muốn tin tự biến mất sau 24 giờ, bạn thiết kế retention tách tenant và cách xóa dữ liệu qua backup ra sao?
Một ứng dụng nhắn tin trên nhiều khu vực đặt database chính ở một region, người dùng ở châu lục khác thấy độ trễ gửi tăng, bạn so sánh region affinity với ghi đa vùng và tính nhất quán theo conversation như thế nào?
Một API gửi tin nhắn phụ thuộc dịch vụ kiểm duyệt nhưng dịch vụ này ngừng hoạt động trong giờ cao điểm, bạn thiết kế hàng đợi, trạng thái chờ kiểm tra và chính sách fail-open hoặc fail-closed theo loại nội dung như thế nào?
Một nhóm người dùng báo thiếu tin trong lịch sử nhưng metric số tin gửi thành công vẫn đạt, bạn thiết kế reconciliation giữa log nhận, durable storage, delivery cursor và client acknowledgement như thế nào?
Một hệ thống nhắn tin cho phép tìm kiếm hội thoại cũ nhưng nội dung mới phải lập chỉ mục bất đồng bộ, bạn định nghĩa độ trễ tìm kiếm chấp nhận được và cách giải thích dữ liệu chưa được index như thế nào?
Một startup nhắn tin mới có lưu lượng tăng đều nhưng chi phí lưu sự kiện read receipt vượt chi phí tin nhắn, bạn đánh giá sampling, coalescing và thiết kế lưu trạng thái đủ dùng như thế nào?
Một ứng dụng bảng tin có 3 triệu người dùng hoạt động mỗi ngày và trung bình 30 lần mở feed, bạn ước lượng số lần đọc, số bài đăng mới và đỉnh tải cần phục vụ trong giờ cao điểm như thế nào?
Một ứng dụng bảng tin muốn hiển thị bài từ người theo dõi gần như tức thì nhưng một người nổi tiếng có 12 triệu follower, bạn lựa chọn chiến lược fanout cho người dùng thường và người nổi tiếng như thế nào?
Một sản phẩm dùng fanout-on-write cho mọi bài đăng và khi người nổi tiếng đăng một video thì hệ thống ghi hàng triệu feed entry gây nghẽn, bạn thiết kế ngưỡng chuyển sang fanout-on-read hoặc mô hình hybrid ra sao?
Một hệ thống bảng tin chỉ đọc bài mới nhất bằng truy vấn join giữa follow graph và posts, p95 tăng khi người dùng theo dõi 20 nghìn tài khoản, bạn phân tích điểm nghẽn và thiết kế precomputation phù hợp như thế nào?
Một bảng tin cá nhân hóa phải đáp ứng 200 mili giây p95 nhưng thuật toán xếp hạng cần hơn một giây để chấm điểm toàn bộ ứng viên, bạn chia candidate generation, ranking và caching theo ngân sách độ trễ như thế nào?
Một ứng dụng feed sử dụng pagination offset nhưng bài mới được đăng liên tục khiến người đọc thấy bài lặp hoặc mất, bạn thiết kế cursor gắn với điểm xếp hạng và phiên bản snapshot như thế nào?
Một người dùng follow tài khoản mới và muốn thấy bài cũ của tài khoản đó ngay, nhưng feed cache hiện chỉ chứa các bài fanout trước khi follow, bạn thiết kế backfill và hợp đồng độ trễ đồng bộ như thế nào?
Một người dùng unfollow tài khoản nhưng feed đã ghi trước đó vẫn hiển thị bài của tài khoản này, bạn thiết kế invalidation hoặc read-time filtering theo điều kiện riêng tư như thế nào?
Một tài khoản chuyển từ công khai sang riêng tư trong khi bài đã nằm ở cache của nhiều người, bạn xác định vị trí kiểm tra quyền đọc và cách thu hồi dữ liệu khỏi fanout entry ra sao?
Một người dùng chặn tài khoản khác nhưng một API feed dùng cache lâu không xét mối quan hệ block mới, bạn thiết kế lớp authorization và chiến lược tránh leak bài sau thay đổi quyền như thế nào?
Một bài viết bị tác giả xóa sau khi đã được phân phối tới hàng triệu feed, bạn thiết kế tombstone, invalidation và kiểm tra truy cập khi người dùng mở bài như thế nào?
Một bảng tin có phần đếm like cập nhật tức thời, nhưng hàng nghìn request đồng thời vào một bài hot khiến một hàng database bị tranh chấp, bạn tách counters và phần hiển thị chấp nhận eventual consistency như thế nào?
Một người dùng bấm like rồi offline, client retry sau khi kết nối lại và tạo hai phản ứng cho cùng bài, bạn thiết kế khóa duy nhất và trạng thái toggle khi có request lặp như thế nào?
Một nền tảng cho phép chia sẻ lại bài và bài chia sẻ giữ tham chiếu đến bản gốc, nhưng bản gốc bị ẩn vì vi phạm chính sách, bạn thiết kế mô hình dữ liệu và kiểm tra quyền hiển thị bài chia sẻ như thế nào?
Một hệ thống bảng tin có tỷ lệ đọc/ghi 500:1 nhưng lưu mọi feed entry trong database đắt tiền, bạn đánh giá cache phân tầng, TTL và chi phí đọc theo workload như thế nào?
Một feed phục vụ hàng chục vùng địa lý với nội dung theo vị trí, khi truy vấn từ vùng khác dữ liệu bị stale vài phút, bạn xác định mức tươi mới và nơi tính toán feed theo phạm vi địa lý ra sao?
Một hệ thống chạy chiến dịch quảng cáo và muốn chèn một bài tài trợ vào mỗi 20 bài trong feed, bạn thiết kế giao diện phối trộn, hạn mức hiển thị và kiểm soát độ trễ xếp hạng như thế nào?
Một hệ thống bảng tin dùng vector embedding để cá nhân hóa nhưng người dùng mới chưa có lịch sử tương tác, bạn thiết kế cold-start fallback và mục tiêu đo chất lượng danh sách như thế nào?
Một đội ranking triển khai mô hình mới làm CTR tăng nhưng độ trễ p99 vượt SLO và chi phí inference gấp bốn, bạn xây tiêu chí quyết định rollout, canary và điều chỉnh phương án như thế nào?
Một hệ thống feed tạo candidate bằng nhiều nguồn nhưng việc hợp nhất làm trùng bài được repost ở các kênh khác nhau, bạn thiết kế dedup theo identity của bài và chính sách giữ ngữ cảnh chia sẻ như thế nào?
Một bài viết có ảnh lớn được hiển thị trên feed 10 triệu lần mỗi ngày và media service trở thành điểm nghẽn, bạn thiết kế CDN, image variants và quy trình invalidation khi ảnh bị xóa như thế nào?
Một hệ thống phát thông báo bài mới cho follower nhưng 99% người dùng không mở ứng dụng ngay, bạn cân nhắc chi phí push fanout, batch và giới hạn thông báo mà không làm chậm feed như thế nào?
Một nền tảng cần phát hiện nội dung vi phạm sau khi bài đã xuất hiện trên feed, bạn thiết kế trạng thái moderation, gỡ nội dung và dấu vết quyết định để không phân phối tiếp như thế nào?
Một bảng tin hiển thị cùng một số điểm xếp hạng ở nhiều trang nhưng bài tự đổi thứ tự do tương tác mới, bạn chọn hợp đồng ổn định trong một phiên đọc và thiết kế cursor ra sao?
Một hệ thống muốn đếm lượt xem từng bài qua event stream, nhưng event có thể trễ và trùng do retry, bạn thiết kế aggregation theo cửa sổ thời gian và mức sai số được phép như thế nào?
Một ứng dụng bảng tin bị bot mở lại một trang liên tục làm lượt view tăng ảo và chỉ số ranking bị ảnh hưởng, bạn xây giới hạn tín hiệu, phát hiện lạm dụng và khả năng kiểm toán như thế nào?
Một nền tảng chỉ có ngân sách 2 nghìn USD mỗi tháng để phục vụ feed 50 nghìn DAU nhưng đang định xây streaming pipeline nhiều tầng, bạn bảo vệ lựa chọn thiết kế tối giản và tiêu chí nâng cấp theo dữ liệu đo như thế nào?
Một đội triển khai feed với cache hit 95% nhưng 5% cache miss đều xảy ra cùng lúc khi bài hot hết TTL, bạn thiết kế cache warming, request coalescing và bảo vệ database như thế nào?
Một ứng dụng gọi xe tại thành phố có 50 nghìn tài xế và 500 nghìn chuyến mỗi ngày, tài xế gửi tọa độ mỗi 4 giây khi hoạt động, bạn ước lượng số sự kiện vị trí mỗi giây và nhu cầu lưu trạng thái nóng ra sao?
Một dịch vụ gọi xe muốn tìm tài xế trong bán kính 3 km với p95 dưới 150 mili giây, bạn thiết kế geo-index, cập nhật vị trí và lọc trạng thái sẵn sàng như thế nào?
Một hệ thống tìm tài xế gần nhất bằng quét toàn bộ bảng vị trí, khi số tài xế tăng gấp 20 thì API ghép chuyến chậm mạnh, bạn so sánh các cách lập chỉ mục không gian và phân vùng địa lý như thế nào?
Một ứng dụng gọi xe lưu vị trí tài xế trong database quan hệ bằng ghi mới mỗi giây và chi phí IOPS vượt ngân sách, bạn tách vị trí hiện thời khỏi lịch sử di chuyển và thiết kế retention như thế nào?
Một tài xế mất kết nối di động trong hai phút nhưng vẫn còn vị trí cuối trên bản đồ, hệ thống tiếp tục phân công chuyến mới, bạn thiết kế lease/TTL và kiểm tra trạng thái online hợp lệ như thế nào?
Một hành khách đặt xe trong giờ cao điểm và có hai tiến trình cùng gửi lời mời cho một tài xế, dẫn tới hai đơn đều được xác nhận, bạn thiết kế reservation, idempotency và chuyển trạng thái nguyên tử ra sao?
Một chuyến xe được hai tài xế chấp nhận gần như cùng lúc qua hai region khác nhau, bạn thiết kế cơ chế chọn người thắng và xử lý thông báo chấp nhận bị từ chối như thế nào?
Một hệ thống ghép chuyến muốn tối ưu ETA thay vì khoảng cách đường chim bay, nhưng gọi API bản đồ cho mọi cặp tài xế-hành khách quá đắt, bạn tổ chức bộ lọc ứng viên và định tuyến theo nhiều giai đoạn như thế nào?
Một tài xế được ưu tiên nhận cuốc quá nhiều vì luôn đứng ở điểm nóng, trong khi các tài xế khác đợi lâu, bạn thiết kế metric công bằng và cách cân bằng thời gian đón với phân phối cơ hội như thế nào?
Một ứng dụng có 100 nghìn người mở bản đồ cùng lúc và mỗi người theo dõi nhiều xe chuyển động, bạn thiết kế tần suất cập nhật vị trí, lọc sự kiện và cơ chế giảm lưu lượng trên di động như thế nào?
Một backend gửi vị trí tài xế theo WebSocket cho hành khách nhưng khi client chuyển sang nền thì vẫn nhận dữ liệu liên tục, bạn tổ chức subscription và độ phân giải theo trạng thái ứng dụng như thế nào?
Một dịch vụ gọi xe muốn dự đoán ETA từ GPS nhưng dữ liệu vị trí có nhiễu và một số gói đến sai thứ tự, bạn thiết kế bộ lọc theo timestamp, phiên vị trí và confidence score ra sao?
Một tài xế đến điểm đón rồi hủy chuyến, trong khi client hành khách vẫn hiển thị trạng thái tài xế đã nhận, bạn thiết kế state machine và đồng bộ sự kiện thay đổi trạng thái như thế nào?
Một chuyến có các trạng thái requested, assigned, arrived, in-progress và completed nhưng callback thanh toán đến trước thông báo kết thúc, bạn thiết kế ràng buộc chuyển trạng thái và xử lý sự kiện đến lệch thứ tự ra sao?
Một hành khách bấm đặt xe hai lần vì giao diện bị treo nhưng backend tạo hai chuyến và khóa hai tài xế, bạn thiết kế idempotency key theo ý định đặt xe và phản hồi khi retry như thế nào?
Một dịch vụ hủy chuyến và một dịch vụ thu phí phạt cập nhật dữ liệu riêng, nếu một bên thành công một bên thất bại thì khách bị tính tiền sai, bạn thiết kế saga hoặc cơ chế bù trừ cùng nhật ký trạng thái như thế nào?
Một cuốc xe được thanh toán qua cổng bên thứ ba trả timeout sau khi đã trừ tiền, client retry tạo lần thu thứ hai, bạn thiết kế payment intent, idempotency và đối soát với nhà cung cấp như thế nào?
Một hệ thống tính surge pricing theo cung cầu mỗi phút nhưng dữ liệu vị trí tài xế cập nhật trễ làm hệ số giá dao động mạnh, bạn thiết kế smoothing, giới hạn thay đổi và cách lưu giá đã báo cho khách như thế nào?
Một hành khách được báo giá 120 nghìn đồng nhưng kết thúc chuyến sau giờ cao điểm, hệ thống tính theo bảng giá mới gây tranh chấp, bạn thiết kế fare quote, phiên bản bảng giá và chính sách điều chỉnh như thế nào?
Một tài xế đi qua ranh giới hai vùng hoạt động khi đang có cuốc, khiến hai shard đều muốn quản lý trạng thái tài xế, bạn thiết kế ownership và chuyển vùng mà không phân công trùng như thế nào?
Một ứng dụng gọi xe mở rộng từ một thành phố sang 30 thành phố, mỗi nơi có quy định và đơn vị tiền khác nhau, bạn thiết kế cấu hình địa phương, phân vùng dữ liệu và ranh giới nghiệp vụ như thế nào?
Một hệ thống ghép chuyến dùng queue chung cho toàn quốc, khi một thành phố tổ chức sự kiện lớn các chuyến vùng khác cũng chậm, bạn thiết kế phân vùng hàng đợi theo địa lý và bảo đảm công bằng như thế nào?
Một ứng dụng gọi xe nhận 10 nghìn yêu cầu đặt chuyến đồng thời khi trời mưa, nhưng nguồn tài xế chỉ đáp ứng 20%, bạn thiết kế admission control, hàng chờ và thông báo ETA cho hành khách như thế nào?
Một hệ thống vận hành xuyên hai region nhưng dịch vụ phân công tài xế của region chính bị lỗi, bạn xác định RTO, dữ liệu tối thiểu cần phục hồi và cách tránh hai region cùng phân công một cuốc như thế nào?
Một nền tảng cần cho hành khách chia sẻ hành trình trực tiếp với người thân nhưng link chia sẻ có thể bị chuyển tiếp ngoài ý muốn, bạn thiết kế thời hạn truy cập, khả năng thu hồi và che vị trí sau chuyến như thế nào?
Một dịch vụ lưu lịch sử định vị toàn bộ tài xế trong nhiều năm dù nghiệp vụ chỉ cần vài tháng để giải quyết khiếu nại, bạn thiết kế lifecycle dữ liệu nhạy cảm và cơ chế xóa có kiểm chứng như thế nào?
Một hệ thống dùng thuật toán ghép chuyến mới giảm thời gian chờ trung bình nhưng tăng tỷ lệ hủy của tài xế, bạn thiết kế A/B test và bộ chỉ số chất lượng để quyết định giữ hay rollback như thế nào?
Một doanh nghiệp muốn ra mắt MVP gọi xe cho một thành phố trong tám tuần với bốn kỹ sư, bạn chọn mức đơn giản hóa hợp lý cho geo lookup, dispatch và payment rồi xác định điều kiện nâng cấp như thế nào?
Một dịch vụ có database CPU thấp nhưng p99 API cao trong các giờ nhất định, bạn thiết kế quy trình điều tra queueing, connection pool, network, lock contention và downstream calls như thế nào?
Một hệ thống dùng một queue at-least-once để xử lý email, click analytics và payment nhưng mỗi loại dữ liệu có yêu cầu khác nhau, bạn tách hợp đồng delivery và idempotency cho từng consumer như thế nào?
Một nhóm muốn dùng distributed transaction cho tất cả thao tác của URL shortener, chat và ride-hailing dù nhiều luồng chỉ cần consistency cuối cùng, bạn xác định nơi thật sự cần atomicity và chi phí phối hợp ra sao?
Một công ty sử dụng một cụm database cho ba sản phẩm, giờ cao điểm của feed làm tăng độ trễ thanh toán gọi xe, bạn thiết kế workload isolation và quy trình phân chia tài nguyên khi ngân sách cố định như thế nào?
Một đợt triển khai làm tăng lỗi 5xx từ 0,05% lên 2% nhưng chỉ ở một region, bạn xác định chỉ số canary, chính sách dừng rollout và quy trình rollback mà không làm mất dữ liệu như thế nào?
Một dịch vụ ghi dữ liệu quan trọng sang queue rồi xác nhận thành công trước khi queue thực sự bền vững, sau sự cố mất điện một số lệnh biến mất, bạn thiết kế ranh giới acknowledgement và durability như thế nào?
Một hệ thống có lưu lượng ổn định nhưng phí egress liên vùng tăng gấp ba sau khi thêm region mới, bạn thiết kế chiến lược data locality, nén và phân tích chi phí theo đường dữ liệu như thế nào?
Một startup cần so sánh giải pháp managed queue với vận hành cluster Kafka tự quản ở mức 2 nghìn sự kiện mỗi giây, bạn lập mô hình tổng chi phí nhân sự, độ tin cậy và lộ trình tăng tải như thế nào?
Một đội muốn dùng active-active multi-region ngay từ khi MVP, nhưng chưa có yêu cầu kinh doanh về mất vùng hoặc latency xuyên lục địa, bạn bảo vệ lựa chọn khởi đầu đơn giản và các chỉ số kích hoạt mở rộng ra sao?
Một hệ thống cache giữ dữ liệu lâu để giảm hóa đơn database nhưng bài đã xóa vẫn có thể đọc được vài phút, bạn xây ma trận dữ liệu nhạy cảm, TTL và kiểm tra quyền tại thời điểm đọc như thế nào?
Một nền tảng lưu log payload đầy đủ của chat và hành trình gọi xe để debug, nhưng phát sinh rủi ro dữ liệu cá nhân, bạn thiết kế logging với redaction, sampling và retention có thể kiểm toán như thế nào?
Một hệ thống tải tăng theo chu kỳ ngày đêm nhưng autoscaling chỉ dựa CPU và không phản ứng với queue lag, bạn thiết kế tập metric scaling phù hợp cho API, worker và storage như thế nào?
Một dịch vụ có backlog worker ngày càng tăng dù số request nhận không đổi, bạn phân tích arrival rate, processing rate, retry amplification và thiết kế backpressure trước khi tăng server như thế nào?
Một hệ thống công bố thời gian đáp ứng 200 mili giây nhưng chỉ đo trung bình, trong khi 1% người dùng phải chờ hơn 5 giây, bạn thiết kế SLI theo phân vị và phân đoạn request để nhìn rõ tail latency ra sao?
Một nhóm chuẩn bị capacity plan cho sự kiện lớn gấp 30 lần ngày thường nhưng chỉ thử bằng dữ liệu rỗng và request cache hit, bạn xây workload test gồm warm/cold cache, đọc/ghi và failure injection như thế nào?
Một hệ thống cần kiểm tra khả năng khôi phục từ backup nhưng nhóm chưa từng thử restore, bạn thiết kế diễn tập mất shard, mất region và xác minh dữ liệu sau khôi phục theo RPO/RTO như thế nào?
Một API cần chuyển từ phiên bản v1 sang v2 mà có hàng triệu ứng dụng di động cập nhật chậm, bạn thiết kế tương thích request/response, giai đoạn dual support và metric tắt v1 như thế nào?
Một nền tảng có nhiều nhóm phát triển tự thay schema event trên queue chung, khiến consumer cũ hỏng khi thêm trường bắt buộc, bạn thiết kế quản lý phiên bản hợp đồng sự kiện và kiểm thử tương thích như thế nào?
Một công ty theo dõi tổng chi phí trên một triệu request nhưng không thấy chi phí theo tenant, sản phẩm và workload, bạn thiết kế cost attribution và ngân sách để so sánh phương án kiến trúc như thế nào?
Một hệ thống mới được đề xuất dùng mười microservice, ba loại database và hai message broker, nhưng phải ra mắt trong sáu tuần, bạn trình bày hai phương án kiến trúc cùng giả định, rủi ro, chi phí và điều kiện chuyển đổi như thế nào?
Một ban lãnh đạo yêu cầu hạ 35% chi phí hạ tầng mà không đổi SLO cốt lõi của nhắn tin và gọi xe, bạn ưu tiên các thí nghiệm cache, right-sizing, batch processing và loại bỏ công việc không cần thiết theo cách nào?
Một kiến trúc được duyệt dựa trên 1 triệu DAU nhưng sau 12 tháng chỉ đạt 50 nghìn DAU và chi phí cố định lớn, bạn đánh giá lại quyết định phân mảnh, replica, streaming và kế hoạch thu gọn ra sao?
Một hệ thống đang gặp nhiều sự cố do config drift giữa staging và production, bạn thiết kế quy trình hạ tầng dưới dạng mã, kiểm soát secrets và kiểm thử phát hành mà không làm rộng quyền truy cập như thế nào?
Một đội sử dụng API bên thứ ba cho bản đồ, SMS và push, nhưng một nhà cung cấp ngừng hoạt động vào giờ cao điểm, bạn thiết kế timeout, circuit breaker, fallback và giới hạn tác động của lỗi dây chuyền như thế nào?
Một hệ thống cần giải thích quyết định trade-off giữa latency, consistency và cost cho lãnh đạo không chuyên kỹ thuật, bạn tổ chức bản thiết kế gồm giả định, sơ đồ luồng, dữ liệu đo, rủi ro và tiêu chí đổi phương án như thế nào?
