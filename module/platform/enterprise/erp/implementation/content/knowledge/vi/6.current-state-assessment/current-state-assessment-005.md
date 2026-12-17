# Đo khối lượng giao dịch, mùa cao điểm và thời gian xử lý khi khảo sát hiện trạng ERP

## 1. Mục tiêu của hoạt động đo lường hiện trạng

Trong dự án **ERP_IMPLEMENTATION**, khảo sát hiện trạng (*current-state assessment*, hay *as-is assessment*) là bước thu thập bằng chứng về cách doanh nghiệp đang vận hành trước khi quyết định quy trình tương lai, lựa chọn giải pháp, khảo sát chênh lệch (*fit-gap*), thiết kế cấu hình, tùy chỉnh và tích hợp. Một nội dung quan trọng là **đo khối lượng giao dịch, mùa cao điểm và thời gian xử lý**, thay vì chỉ hỏi người dùng “mỗi ngày nhiều đơn không?” hoặc “hệ thống hiện tại có chậm không?”.

Kết quả đo được sử dụng để:

- Xác định phạm vi, độ phức tạp và mức ưu tiên các quy trình bán hàng, mua hàng, tồn kho, sản xuất, kế toán, nhân sự hoặc dịch vụ liên quan.
- Thiết lập yêu cầu phi chức năng về **năng lực xử lý, độ trễ, tính sẵn sàng, xử lý đồng thời và thời gian hoàn thành batch**.
- Ước lượng công sức cấu hình, phát triển phần mở rộng, di chuyển dữ liệu, thiết kế tích hợp và đối soát.
- Thiết kế kịch bản **SIT (kiểm thử tích hợp hệ thống)**, **UAT (nghiệm thu người dùng)**, kiểm thử hiệu năng và diễn tập chuyển đổi (*cutover*).
- Nhận diện điểm nghẽn, công việc chờ, thao tác thủ công, mùa vụ và những rủi ro có thể ảnh hưởng thời điểm go-live.
- Xây dựng đường cơ sở (*baseline*) để so sánh trước và sau khi triển khai, đồng thời đo lợi ích thực tế trong giai đoạn hỗ trợ vận hành (*hypercare*).

Ba câu hỏi trọng tâm:

1. **Có bao nhiêu giao dịch?** Đếm đúng loại giao dịch, quy trình, đơn vị và thời gian.
2. **Khi nào khối lượng tăng đột biến?** Phân biệt ngày, giờ, đợt chốt sổ và mùa kinh doanh.
3. **Mỗi giao dịch mất bao lâu để hoàn thành?** Tách thời gian thao tác, thời gian chờ, thời gian máy xử lý và thời gian xử lý ngoại lệ.

**Không đồng nhất khối lượng giao dịch với số người dùng hay số dòng dữ liệu.** Một đơn hàng có thể chứa nhiều dòng hàng, kích hoạt nhiều bút toán, giao diện tích hợp và bước phê duyệt. Nhiều người đăng nhập không có nghĩa tất cả đều gửi giao dịch ở cùng một thời điểm.

## 2. Xác định đơn vị đo trước khi lấy số liệu

Một con số chỉ hữu ích khi người đọc biết **đang đếm đối tượng nào, ở trạng thái nào, trong thời gian nào và theo bộ phận nào**.

| Đối tượng | Ví dụ đơn vị đo | Lưu ý phạm vi |
| --- | --- | --- |
| Bán hàng | Đơn bán hàng/ngày; dòng đơn/giờ; hóa đơn/ngày | Đơn tạo mới khác đơn được duyệt hoặc đã giao; dòng đơn khác đơn |
| Mua hàng | Yêu cầu mua, đơn mua, dòng mua, lần nhận hàng | Cần tách tạo mới, sửa, phê duyệt, hủy và trả hàng |
| Kho | Lệnh nhập/xuất, dòng xuất, lượt quét, giao dịch điều chỉnh | Một lần xuất kho có thể gồm nhiều dòng và lượt quét |
| Kế toán | Chứng từ, dòng bút toán, lần ghi sổ, lần đối soát | Chứng từ nháp, đã ghi sổ, đảo và điều chỉnh là các trạng thái khác nhau |
| Sản xuất | Lệnh sản xuất, công đoạn, lần xác nhận hoàn thành | Cần nêu đơn vị sản phẩm, mẻ hoặc lệnh |
| Tích hợp | Sự kiện nghiệp vụ, thông điệp gửi/nhận, lần retry, lỗi | Một sự kiện có thể sinh nhiều thông điệp; retry không phải giao dịch nghiệp vụ mới |
| Batch và báo cáo | Số job, số bản ghi/job, thời lượng chạy, thời điểm phải xong | Đếm cả dữ liệu đầu vào, lỗi, số bản ghi đầu ra và khoảng thời gian xử lý |

### 2.1. Từ điển dữ liệu đo lường

Trước khi truy xuất dữ liệu, lập *measurement dictionary* tối thiểu với các trường:

| Trường | Ý nghĩa |
| --- | --- |
| Mã chỉ số | Ví dụ VOL-SO-01, PEAK-SO-01, TIME-APP-01 |
| Tên và định nghĩa | “Số đơn bán hàng hợp lệ được tạo mới mỗi ngày” |
| Đơn vị quan sát (*grain*) | Một đơn, một dòng hàng, một lần xử lý, một sự kiện hoặc một yêu cầu API |
| Bộ lọc và trạng thái | Công ty, chi nhánh, hệ thống, loại giao dịch; có tính đơn hủy/nháp hay không |
| Mốc thời gian | Thời điểm tạo, xác nhận, ghi sổ hoặc hoàn tất; múi giờ và cách phân chia ngày |
| Công thức và nguồn | Bảng/log/hồ sơ đối soát; khóa định danh để tránh đếm trùng |
| Khoảng khảo sát | Ngày bắt đầu/kết thúc, lịch hoạt động, ngày nghỉ, ngày có dữ liệu thiếu |
| Người xác nhận | Process owner cùng người quản trị dữ liệu hoặc hệ thống nguồn |

Ví dụ: “1.000 đơn/ngày” có thể là 1.000 đơn tạo mới, hoặc 800 đơn mới cộng 200 lần sửa đơn. Hai cách đếm phục vụ hai mục tiêu khác nhau; không được gộp khi so sánh hiệu suất xử lý đơn.

### 2.2. Các quy tắc kiểm đếm quan trọng

- **Trùng lặp:** Đếm giao dịch nghiệp vụ theo ID duy nhất; nếu tính số lần gọi API, ghi thành chỉ số riêng gồm cả retry.
- **Giao dịch hủy/đảo:** Tách số lượng phát sinh, số lượng bị hủy, số lượng hiệu lực và số lượng cần làm lại. Không tự loại bỏ các giao dịch lỗi khi đánh giá tải hệ thống.
- **Giao dịch nhiều lần xử lý:** Một đơn có thể được tạo, sửa, duyệt, xuất kho và xuất hóa đơn; từng sự kiện được đếm riêng theo bước quy trình.
- **Ngày làm việc và ngày lịch:** Ghi rõ mẫu số. Không lấy số đơn trong tháng chia số ngày lịch rồi gọi kết quả là “bình quân ngày làm việc”.
- **Múi giờ:** Chuẩn hóa thời gian sự kiện (ví dụ lưu UTC, hiển thị giờ địa phương của đơn vị); ghi rõ quy tắc thời điểm cuối ngày khi giao dịch chạy xuyên ngày.
- **Quy mô đa đơn vị:** Giữ số liệu theo pháp nhân/kho/kênh nếu các đơn vị sẽ cùng dùng ERP; tổng hợp chỉ sau khi kiểm tra cách định nghĩa thống nhất.

## 3. Bộ chỉ số khối lượng giao dịch

Nên mô tả cả **mức thông thường** và **phân phối theo thời gian**, không chỉ một số trung bình.

| Chỉ số | Công thức hoặc cách xác định | Dùng để làm gì |
| --- | --- | --- |
| Tổng lượng theo kỳ | Đếm giao dịch hợp lệ theo định nghĩa trong kỳ | Xác định quy mô lịch sử và tải dữ liệu |
| Bình quân ngày | Tổng giao dịch / số ngày đủ điều kiện trong kỳ | Tham chiếu mức hoạt động thông thường |
| Trung vị ngày (P50) | Mức mà khoảng một nửa số ngày có lượng thấp hơn hoặc bằng | Hạn chế ảnh hưởng của ngày đột biến |
| Ngày lớn nhất | Giá trị lớn nhất theo ngày trong mẫu | Tìm mốc tải cao thực tế |
| P90/P95/P99 theo ngày | Phân vị của các mức giao dịch/ngày trong kỳ | Hiểu mức tải cao xảy ra lặp lại |
| Đỉnh theo giờ/15 phút | Lượng phát sinh lớn nhất trong cửa sổ thời gian tương ứng | Thiết kế hồ sơ tải hiệu năng và giới hạn tích hợp |
| Dòng/giao dịch | Tổng số dòng / tổng giao dịch theo cùng kỳ và tập dữ liệu | Ước lượng tải chi tiết, lưu trữ, xử lý batch |
| Tỷ lệ sửa/hủy/lỗi | Số sự kiện thuộc nhóm / mẫu số đã định nghĩa | Đánh giá khối lượng thao tác lại và ngoại lệ |
| Backlog cuối ngày | Số giao dịch còn chờ tại thời điểm chốt | Phát hiện tồn đọng quy trình |
| Tăng trưởng | (Lượng kỳ hiện tại – lượng kỳ gốc) / lượng kỳ gốc | Lập giả định cho quy mô vận hành tương lai |

**Phân vị** cần được tính trên đúng tập quan sát. P95 của **số đơn/ngày** không phải P95 của **thời gian xử lý từng đơn**. Hai chỉ số có đơn vị, ý nghĩa và nguồn dữ liệu khác nhau.

### 3.1. Đừng dùng số trung bình làm tải cực đại

Bình quân ngày che giấu các đợt tăng ngắn: có thể xảy ra dồn đơn từ kênh bán hàng sau chương trình khuyến mại, dồn ghi sổ trước chốt kỳ, nhập kho cuối ca hoặc tái gửi thông điệp sau sự cố mạng.

Nên lập ba lớp phân phối:

1. **Theo tháng/tuần:** Nhận diện mùa vụ, chu kỳ kinh doanh và xu hướng tăng trưởng.
2. **Theo ngày trong tuần/ngày trong tháng:** Nhận diện đầu tuần, ngày khóa sổ, ngày trả lương, ngày khuyến mại.
3. **Theo giờ/15 phút hoặc cửa sổ phù hợp:** Xác định đỉnh trong ca, giờ cao điểm của kênh bán hoặc giờ chạy batch.

Nếu hệ thống nguồn không có thời gian sự kiện đủ chi tiết, ghi rõ giới hạn dữ liệu và thu thập bổ sung bằng log, snapshot hoặc quan sát ở những ngày đại diện.

## 4. Đo mùa cao điểm và tác động đến thiết kế ERP

### 4.1. Phân biệt các dạng cao điểm

| Loại cao điểm | Ví dụ | Tác động cần xem |
| --- | --- | --- |
| **Mùa vụ kinh doanh** | Lễ, Tết, khai giảng, mùa thu hoạch, cao điểm thương mại | Đơn, dòng hàng, hàng trả lại, giao dịch kho, hóa đơn |
| **Chu kỳ tài chính** | Chốt tháng/quý/năm, tính lương, ghi nhận khấu hao | Ghi sổ, đối soát, báo cáo và batch phải hoàn tất trong cửa sổ hẹp |
| **Chu kỳ vận hành** | Đầu ca kho, cuối ca, giờ nhận hàng, ngày nhập hàng định kỳ | Người dùng đồng thời, lượt quét, số giao dịch khóa cùng dữ liệu |
| **Sự kiện chiến dịch** | Flash sale, đổi giá hàng loạt, khai trương chi nhánh | Lượng truy cập/bản ghi tăng nhanh, tích hợp burst |
| **Sự cố và phục hồi** | Hệ thống nguồn ngừng truyền rồi phát lại backlog | Retry, hàng đợi, chống trùng, khả năng xử lý bắt kịp |

**Đỉnh theo giờ không đủ đại diện cho một sự cố dồn tải vài phút.** Nếu cần thiết kế API hoặc thiết bị kho, khảo sát thêm cửa sổ 1–5–15 phút, tốc độ phát sinh thông điệp và hàng đợi. Đối với tài chính, đôi khi **thời điểm chốt sổ** và thời gian phải hoàn thành batch quan trọng hơn tốc độ nhập từng chứng từ.

### 4.2. Hệ số đỉnh và giới hạn sử dụng

Có thể tính:

**Hệ số đỉnh ngày = Số giao dịch ngày lớn nhất / Bình quân giao dịch ngày**.

**Hệ số đỉnh giờ = Số giao dịch giờ cao nhất / Bình quân giao dịch trên một giờ hoạt động tương đương**.

Hai hệ số này chỉ có ý nghĩa khi mẫu số được định nghĩa rõ: bình quân giờ có thể lấy trên **toàn bộ giờ hoạt động** hoặc chỉ **giờ trong ngày cao điểm**; kết quả khác nhau. Không dùng một hệ số đỉnh như hệ số chung cho mọi loại giao dịch, vì thời điểm bùng nổ của bán hàng, kho và kế toán có thể khác nhau.

Ngoài đỉnh tối đa, cần mô tả **độ dài cao điểm**: 5 phút, 2 giờ, 3 ngày hay 6 tuần. Hệ thống chịu được một đỉnh ngắn có thể không chịu được tải liên tục cả ngày nếu hàng đợi hoặc thời gian xử lý tăng dần.

## 5. Đo thời gian xử lý: người thao tác, chờ và máy xử lý

Một giao dịch có thể được xử lý nhanh ở từng bước nhưng mất nhiều ngày để đi hết quy trình vì phải chờ phê duyệt, dữ liệu hoặc hệ thống khác. Vì vậy, cần tách các khái niệm:

| Chỉ số thời gian | Định nghĩa đo lường | Ví dụ |
| --- | --- | --- |
| **Lead time end-to-end** | Từ sự kiện bắt đầu quy trình đến sự kiện hoàn tất được định nghĩa | Đơn mua được lập đến khi nhận hàng và hạch toán hoàn tất |
| **Cycle time một bước** | Từ lúc bước được bắt đầu đến khi kết thúc, có thể gồm chờ trong bước | Từ lúc trình duyệt đến lúc phê duyệt xong |
| **Touch time / active handling** | Thời gian nhân viên thực sự thao tác | Mở hồ sơ, kiểm tra chứng từ, nhập dữ liệu, xác nhận |
| **Waiting / queue time** | Thời gian giao dịch chờ người, chờ quyết định hoặc chờ dữ liệu | Chờ quản lý duyệt hoặc chờ kho xác nhận số lượng |
| **System response time** | Từ lúc gửi yêu cầu tới khi nhận phản hồi được định nghĩa | Lưu đơn, tìm tồn kho, phê duyệt hoặc gọi API |
| **Batch elapsed time** | Từ lúc job chạy đến lúc hoàn tất theo tiêu chí đã chốt | Chạy cập nhật giá, đồng bộ danh mục, kết chuyển cuối ngày |
| **Rework time** | Phần thời gian phát sinh vì sửa lỗi hoặc nhập lại | Chỉnh mã hàng, xử lý hóa đơn sai, chạy lại đối soát |

**Lưu ý ranh giới:** *Cycle time* và *lead time* có thể có cách dùng khác nhau theo phương pháp cải tiến quy trình. Dự án phải ghi **sự kiện bắt đầu/kết thúc cụ thể** cho mỗi chỉ số, tránh tranh luận thuật ngữ thay vì kiểm tra dữ liệu.

### 5.1. Mẫu phân rã một giao dịch

Giả sử một yêu cầu mua hàng đến hệ thống lúc **09:05**, được nhân viên kiểm tra **09:09–09:13**, được người phê duyệt mở **09:19** và phê duyệt xong **09:23**.

| Thành phần | Thời lượng |
| --- | ---: |
| Từ lúc tạo đến lúc bắt đầu kiểm tra: 09:05–09:09 | 4 phút chờ |
| Nhân viên kiểm tra: 09:09–09:13 | 4 phút thao tác |
| Chờ phê duyệt: 09:13–09:19 | 6 phút chờ |
| Người duyệt xử lý: 09:19–09:23 | 4 phút thao tác |
| **Tổng thời gian hoàn tất** | **18 phút** |
| **Tổng touch time trong ví dụ** | **8 phút** |
| **Tổng thời gian chờ trong ví dụ** | **10 phút** |

Trong ví dụ, **18 = 8 + 10 phút**, vì các khoảng đã được phân loại đầy đủ và không chồng nhau. Khi tính trung vị/P95 trên nhiều giao dịch, **không được cộng đơn giản các phân vị riêng** để suy ra phân vị của tổng thời gian; phải tính lead time riêng theo từng giao dịch.

### 5.2. Phân bố thời gian thay vì chỉ số trung bình

Nên đo:

- **P50 (trung vị):** Một mốc điển hình.
- **P90/P95/P99:** Phần đuôi chậm cần quan sát nếu ảnh hưởng SLA hoặc chờ liên phòng ban.
- **Min/max và ngoại lệ:** Kiểm tra lỗi dấu thời gian, giao dịch bị treo, cuối tuần, ngày nghỉ và trường hợp quá hạn.
- **Theo nhóm:** Đơn nhỏ/lớn, từng pháp nhân, loại hàng, số dòng, mức phê duyệt, người dùng, kênh, ca làm việc, ngày cao điểm và nghiệp vụ thông thường/ngoại lệ.
- **Tỷ lệ hoàn thành trong ngưỡng:** Ví dụ phần trăm yêu cầu phê duyệt hoàn thành trong 4 giờ làm việc theo quy ước lịch.

Ví dụ khảo sát minh họa trên **100 trường hợp yêu cầu mua hàng đã hoàn tất**, có cùng quy tắc mốc thời gian:

| Chỉ số lead time từ gửi duyệt tới hoàn tất | Kết quả minh họa |
| --- | ---: |
| P50 | 18 phút |
| P90 | 42 phút |
| P95 | 55 phút |
| Lớn nhất | 110 phút |

Đây là **bộ số liệu giả định** để minh họa cách trình bày, không phải chuẩn hiệu năng ERP. Nhóm dự án cần công bố cách tính phân vị, tiêu chí loại dữ liệu lỗi và quy tắc giờ làm việc; đặc biệt không so sánh số đo lịch với KPI tính theo giờ làm việc khi chưa quy đổi thống nhất.

## 6. Thiết kế phương án lấy dữ liệu hiện trạng

### 6.1. Lập kế hoạch đo trước khi khảo sát

Một kế hoạch đo cần trả lời:

1. **Phạm vi:** Quy trình, công ty, kho, kênh, hệ thống và biến thể nào nằm trong đợt triển khai ERP?
2. **Khoảng lịch sử:** Có đủ một chu kỳ mùa vụ quan trọng không? Chọn tối thiểu kỳ bao trùm cao điểm liên quan nếu dữ liệu có sẵn, ghi giới hạn khi chưa đủ.
3. **Định nghĩa:** Đơn vị giao dịch, trạng thái, mốc thời gian, mẫu số, ngoại lệ, múi giờ, cách xử lý trùng và retry.
4. **Nguồn:** ERP cũ, CRM, POS, WMS, bảng nhập liệu, log API, hệ thống ticket, báo cáo kế toán, lịch chốt kỳ và quan sát thực tế.
5. **Phân công:** Ai trích xuất, ai kiểm tra quyền truy cập dữ liệu, ai đối soát và ai ký xác nhận?
6. **Đầu ra:** Bảng số liệu có nguồn, phương pháp tính, biểu đồ phân bố, điểm nghẽn, nhận định và danh sách yêu cầu cần xác minh tiếp.

Với doanh nghiệp có mùa cao điểm hằng năm, **12 tháng gần nhất** là kỳ khảo sát tham khảo tốt khi dữ liệu sẵn có; nếu chu kỳ ngành dài hơn hoặc vừa trải qua thay đổi lớn, cần thêm kỳ so sánh thích hợp. Với hệ thống mới hoạt động vài tháng, phải ghi **mức tin cậy thấp hơn** của kết luận về mùa vụ và bổ sung dữ liệu kinh doanh/sự kiện dự kiến.

### 6.2. Chọn cách thu thập theo chất lượng nguồn

| Cách thu thập | Điểm mạnh | Giới hạn và kiểm soát |
| --- | --- | --- |
| Trích xuất cơ sở dữ liệu/giao dịch | Đếm nhiều giao dịch lịch sử, phân tích theo thời điểm và đơn vị | Cần hiểu trạng thái và quan hệ bảng; xác minh không đếm trùng/thiếu |
| Application/event logs | Đo sự kiện, thời gian phản hồi, lỗi, retry, tải theo phút | Có thể không giữ đủ nghiệp vụ hoặc đã lấy mẫu log; đồng hồ phải nhất quán |
| Báo cáo vận hành hiện có | Nhanh và được bộ phận quen dùng | Có thể tổng hợp theo định nghĩa khác chỉ tiêu cần đo |
| Process mining từ event log | Khám phá các đường đi và thời gian chờ thực tế | Phụ thuộc chất lượng case ID, event timestamp và sự kiện đầy đủ |
| Quan sát trực tiếp/time study | Đo touch time, công việc ngoài hệ thống và thao tác thủ công | Cỡ mẫu nhỏ; người được quan sát có thể làm khác thường |
| Phỏng vấn và nhật ký công việc | Nhận diện mùa vụ, ngoại lệ và nguyên nhân chậm | Dễ bị sai lệch ký ức; cần đối chiếu dữ liệu định lượng |

Không dùng ý kiến phỏng vấn làm bằng chứng duy nhất cho các ngưỡng hiệu năng quan trọng khi có thể trích xuất log/giao dịch. Ngược lại, log hệ thống hiếm khi mô tả đầy đủ công việc qua email, điện thoại, kiểm tra giấy tờ hoặc chờ phê duyệt ngoài hệ thống; cần kết hợp quan sát và phỏng vấn.

### 6.3. Lược đồ dữ liệu quan sát gợi ý

Một bản ghi sự kiện có thể gồm:

~~~text
case_id          = SO-000781            # Mã giao dịch nghiệp vụ, được ẩn danh khi cần
event_id         = EVT-410992           # ID sự kiện, dùng tránh đếm trùng
event_type       = ORDER_APPROVED
event_timestamp  = 2026-08-12T09:23:00+07:00
source_system    = LEGACY_SALES
company_code     = VN01
channel          = ONLINE
order_line_count = 5
status           = SUCCESS
correlation_id   = INT-REQ-1092         # Ghép sự kiện qua các hệ thống
~~~

Trường cụ thể phải phù hợp nguồn và chính sách quản trị dữ liệu. Khi chia sẻ cho đối tác, hạn chế dữ liệu cá nhân/nhạy cảm, bảo vệ bí mật truy cập và chỉ dùng dữ liệu cần thiết; điều đó không cản trở việc thống kê khối lượng theo nhóm.

Đối với thời gian xử lý, nên ghép các sự kiện theo **một khóa nghiệp vụ ổn định** và thứ tự thực tế. Nếu hai hệ thống có đồng hồ lệch, kết quả “thời gian âm” là tín hiệu phải chuẩn hóa đồng hồ hoặc đánh dấu dữ liệu chưa tin cậy.

## 7. Kỹ thuật phân tích quy trình liên phòng ban

Nên đo ít nhất một số luồng nghiệp vụ **end-to-end**, vì mục tiêu ERP là kết nối quy trình giữa các đơn vị. Ví dụ:

| Điểm đo | Luồng đặt hàng → thu tiền (*order-to-cash*) | Loại bằng chứng |
| --- | --- | --- |
| Đơn đến | Thời điểm kênh bán hàng ghi nhận đơn hợp lệ | Log bán hàng / giao dịch |
| Vào ERP | Thời điểm ERP nhận và xác nhận đơn | Log tích hợp / ID đối soát |
| Kho xử lý | Thời điểm phát hành lệnh xuất và xác nhận xuất | WMS/ERP / lịch ca |
| Hóa đơn và ghi sổ | Thời điểm hóa đơn phát hành, công nợ ghi nhận | Chứng từ và log kế toán |
| Thanh toán và khớp | Thời điểm thu tiền được khớp với công nợ | Sao kê/giao dịch thanh toán |

Một luồng dài có thể có nhiều thời gian chờ ngoài kiểm soát của máy chủ ERP. Vì vậy, báo cáo phải chỉ ra **bước nào chậm**, do hệ thống, dữ liệu đầu vào, phê duyệt, năng lực nhân sự hay phụ thuộc bên ngoài. Kết luận “mua ERP mới sẽ giảm thời gian quy trình 50%” là không có căn cứ nếu phần lớn chờ nằm ở chính sách phê duyệt hoặc lịch giao hàng.

### 7.1. Tìm nút thắt và tồn đọng

- Lập phân bố lead time từng bước, cùng lượng giao dịch đi qua bước đó.
- Đếm số trường hợp tồn đọng theo nhóm tuổi: dưới 1 ngày, 1–3 ngày, trên 3 ngày (hoặc ngưỡng phù hợp quy trình).
- So sánh tốc độ đến (*arrival rate*) với tốc độ xử lý hoàn tất (*completion rate*) trong cùng kỳ.
- Xác định các trạng thái “quay lại”, sửa chứng từ, duyệt lại, từ chối và lỗi tích hợp.
- Quan sát tại các thời điểm cao điểm để kiểm tra xem hàng đợi có tích lũy và giải tỏa được trước hạn nghiệp vụ không.

Có thể tham khảo **định luật Little** trong hệ thống tương đối ổn định:

\[
L = \lambda W
\]

Trong đó \(L\) là số trường hợp trung bình đang nằm trong hệ thống/hàng chờ được định nghĩa; \(\lambda\) là tốc độ trường hợp hoàn tất hoặc đi vào ở trạng thái ổn định (đơn vị: giao dịch/giờ); \(W\) là thời gian trung bình một trường hợp ở trong phạm vi đo (giờ). Ví dụ nếu một bước ổn định nhận/hoàn tất trung bình **30 yêu cầu/giờ** và mỗi yêu cầu nằm tại bước trung bình **2 giờ**, lượng yêu cầu trung bình đang nằm trong bước đó xấp xỉ **60 yêu cầu**. Công thức không dùng trực tiếp cho một đợt cao điểm tức thời hoặc hàng chờ tăng không ngừng; phải kiểm tra điều kiện ổn định và phạm vi đo thống nhất.

## 8. Ví dụ tính toán khối lượng và đỉnh hoạt động

**Tình huống giả định:** Một công ty phân phối vận hành kênh bán hàng trong **30 ngày lịch**, mỗi ngày có **12 giờ hoạt động**. Số liệu lấy từ hệ thống cũ và đã loại thông điệp retry khỏi số đơn tạo mới. Trong kỳ có:

| Chỉ tiêu đầu vào | Giá trị ví dụ |
| --- | ---: |
| Tổng đơn bán hàng tạo mới hợp lệ | 120.000 đơn / 30 ngày lịch |
| Tổng dòng hàng thuộc các đơn đó | 540.000 dòng |
| Số đơn ngày cao nhất | 8.400 đơn/ngày |
| Số đơn giờ cao nhất (trong ngày cao điểm) | 1.050 đơn/giờ |
| Số giờ hoạt động một ngày | 12 giờ |
| Dự báo tăng số đơn tại thời điểm go-live | 30% so với cơ sở khảo sát |
| Hệ số dự phòng năng lực dùng trong ví dụ | 20% trên tải dự báo |

### 8.1. Tính đường cơ sở

**Bình quân đơn/ngày lịch:**

\[
\frac{120.000\ \text{đơn}}{30\ \text{ngày}}=4.000\ \text{đơn/ngày}
\]

**Số dòng trung bình/đơn:**

\[
\frac{540.000\ \text{dòng}}{120.000\ \text{đơn}}=4{,}5\ \text{dòng/đơn}
\]

**Hệ số đỉnh ngày so với bình quân ngày:**

\[
\frac{8.400}{4.000}=2{,}1
\]

**Bình quân đơn/giờ hoạt động**, với giả định mỗi ngày có đúng 12 giờ hoạt động trong toàn bộ kỳ:

\[
\frac{120.000}{30 \times 12}\approx333{,}33\ \text{đơn/giờ}
\]

**Hệ số đỉnh giờ so với bình quân giờ hoạt động:**

\[
\frac{1.050}{333{,}33}\approx3{,}15
\]

Trong **ngày cao điểm**, bình quân 12 giờ là \(8.400/12=700\) đơn/giờ, nên đỉnh giờ của ngày đó bằng \(1.050/700=1{,}5\) lần bình quân giờ **của riêng ngày cao điểm**. Hai hệ số **3,15** và **1,5** đều đúng nhưng có mẫu số khác nhau; phải ghi rõ khi báo cáo.

### 8.2. Chuyển thành tải tham khảo để thiết kế

Giả sử tạm dùng giờ cao điểm lịch sử làm **đỉnh thiết kế ban đầu**, tăng 30% số đơn và cộng 20% dự phòng theo cách nhân liên tiếp:

\[
1.050 \times 1{,}30 \times 1{,}20=1.638\ \text{đơn/giờ}
\]

Đây là **mức tải mục tiêu minh họa** cho nghiệp vụ đơn hàng, tương đương \(1.638/3.600\approx0{,}455\) đơn/giây bình quân trên giờ đó. Nó **không phải chứng nhận năng lực ERP** và chưa tính burst ngắn, độ phức tạp của đơn, người dùng đồng thời hoặc tác động từ các quy trình khác.

Nếu **giả sử** một đơn gây ra trung bình bốn yêu cầu tích hợp khác nhau, lượng yêu cầu tương ứng là:

\[
1.638 \times 4=6.552\ \text{yêu cầu/giờ}
\]

Hay khoảng **1,82 yêu cầu/giây bình quân trong giờ**. Với thiết kế thực tế, phải kiểm tra bằng log số yêu cầu/đơn, retry, thời điểm phát sinh, các cuộc gọi đồng bộ/không đồng bộ và mức tải từ dữ liệu/kho/kế toán. Không dùng giả định bốn yêu cầu/đơn thay cho số đo thực.

**Cũng không được suy ra 1.638 người dùng đồng thời** từ 1.638 đơn/giờ. Số phiên truy cập, giao dịch đang xử lý, số luồng xử lý server và số yêu cầu API đồng thời cần đo/ước lượng riêng, dựa trên thời lượng giao dịch và mô hình người dùng.

### 8.3. Từ số đo sang câu hỏi cần giải quyết

Từ bảng trên, nhóm triển khai cần xác minh:

1. Tại 1.050 đơn/giờ, khối lượng **dòng đơn**, số lần kiểm tra tồn và ghi sổ thực tế là bao nhiêu?
2. Trong giờ cao điểm có khối lượng xuất kho, hóa đơn và batch tài chính chạy trùng thời điểm không?
3. Có đợt dồn **5 phút** vượt xa bình quân một giờ không? Hàng đợi được giải tỏa trong thời gian cho phép hay tiếp tục tích tụ?
4. 30% tăng trưởng dự báo dựa vào dữ kiện nào? Tăng trưởng đồng đều mọi ngày hay chủ yếu ở khung cao điểm?
5. Cần đặt tiêu chí phản hồi, thông lượng, lỗi và thời gian hoàn tất batch nào cho SIT/UAT và kiểm thử hiệu năng?

**Lưu ý về dữ liệu đỉnh:** Tổng số dòng trung bình/đơn **4,5** chưa chắc phản ánh đơn trong ngày cao điểm. Phải đo số dòng/đơn **của đúng nhóm cao điểm** trước khi suy ra tải ghi chi tiết trong giờ cao nhất.

## 9. Mô tả yêu cầu phi chức năng từ đường cơ sở

Sau khảo sát, cần chuyển số đo thành **yêu cầu có bối cảnh và tiêu chí kiểm chứng**, nhưng không tự sao chép nguyên mức hiện trạng làm cam kết của giải pháp mới.

| Loại yêu cầu | Mô tả nên có | Cách kiểm chứng |
| --- | --- | --- |
| Thông lượng nghiệp vụ | Số giao dịch/giờ, dòng/giao dịch, phối hợp những quy trình nào, thời lượng chịu tải | Chạy hồ sơ tải đã duyệt; đối soát số giao dịch nhận và hoàn thành |
| Thời gian phản hồi | Hoạt động cụ thể, phân vị P95/P99, mức tải, môi trường, vai trò và dữ liệu | Công cụ đo đáp ứng, kết quả lặp lại, thống kê lỗi |
| Đồng thời | Số người dùng hoạt động và mô hình thao tác; số tác vụ đang chạy | Kịch bản người dùng ảo và thực tế tác vụ |
| Batch | Dữ liệu đầu vào, giờ bắt đầu, thời hạn hoàn tất, ưu tiên khi trùng tải | Chạy job trên tập dữ liệu đại diện và kiểm chứng đầu ra |
| Tích hợp | Lượng bản ghi, độ trễ chấp nhận, burst, retry, idempotency và đối soát | Test tải, mất kết nối, phát lại và kiểm đếm không trùng |
| Dung lượng/lưu trữ | Giao dịch mới theo kỳ, dòng chi tiết, lịch sử, lưu vết và chính sách lưu trữ | Ước lượng được rà soát với người sở hữu dữ liệu và đội hạ tầng |
| Tính liên tục | Cửa sổ bảo trì, lịch chốt sổ, yêu cầu phục hồi/đối soát | Diễn tập theo kế hoạch vận hành đã phê duyệt |

Ví dụ về **cấu trúc yêu cầu** (chưa gán ngưỡng chung):

> **NFR-ORD-01:** Trong môi trường và cấu hình được nghiệm thu, khi chạy hồ sơ giao dịch mô phỏng tải đỉnh đã phê duyệt gồm đơn hàng, kiểm tra tồn và hóa đơn, ERP phải hoàn tất ít nhất **[X] đơn/giờ** trong **[Y] giờ liên tiếp**; P95 thời gian phản hồi thao tác **[Z]** không vượt **[T] giây**; tỷ lệ lỗi và chênh lệch đối soát nằm trong **[ngưỡng đã ký]**. Bộ dữ liệu, điều kiện concurrent user, burst, đo đạc và chủ thể ký xác nhận phải được nêu trong phụ lục kiểm thử.

Các ký hiệu **X/Y/Z/T** bắt buộc được chốt theo khảo sát và nhu cầu kinh doanh của dự án. Không có “thời gian phản hồi chuẩn” duy nhất áp dụng cho mọi thao tác ERP.

### Phân biệt sizing với nghiệm thu

Ước lượng năng lực ban đầu nhằm chọn cấu hình/hạ tầng và thiết kế; năng lực phải được **kiểm chứng bằng kiểm thử**. Bài test đạt thông lượng nhưng có giao dịch mất, trùng, hạch toán sai hoặc xử lý chậm vượt thời hạn kinh doanh vẫn không thể xem là đạt chỉ tiêu chất lượng.

## 10. Gắn số đo với dữ liệu, tích hợp, phân quyền và cutover

### 10.1. Di chuyển dữ liệu và đối soát

Khối lượng giao dịch hiện tại giúp dự báo **dữ liệu tiếp tục phát sinh** trong thời gian chuẩn bị chuyển đổi. Tuy nhiên, lượng giao dịch trong tháng không bằng dung lượng dữ liệu cần di chuyển: còn có danh mục, số dư đầu kỳ, lịch sử nhiều năm, tệp đính kèm và quan hệ dữ liệu.

Cần hỏi:

- Phạm vi chuyển đổi là số dư, giao dịch còn mở hay lịch sử theo kỳ?
- Tổng bản ghi theo loại, kích thước dữ liệu, mức trùng và tỷ lệ lỗi?
- Khi nào khóa cập nhật, lấy bản chốt, chạy ETL, đối soát và mở giao dịch ở hệ thống mới?
- Tốc độ nạp và đối soát thực tế trong diễn tập là bao nhiêu, thời lượng dữ liệu tăng thêm giữa hai lần nạp?
- Cần bao nhiêu lần chạy lại khi dữ liệu không đạt, có cơ chế kiểm soát thiếu/trùng không?

Một cutover chỉ có thời gian khóa nghiệp vụ ngắn phải dựa vào **thời gian nạp và đối soát đã thử**, không chỉ dùng số bản ghi chia tốc độ tối đa lý thuyết.

### 10.2. Tích hợp và phân quyền

Khối lượng và burst giúp xác định interface nào phải xử lý không đồng bộ, có hàng đợi, khả năng phát lại hoặc theo dõi tồn đọng. Với quyền truy cập, cần biết **bao nhiêu vai trò và người dùng đồng thời tại cao điểm**, nhưng số người dùng không thay thế phép đo khối lượng giao dịch.

Ví dụ 120 người dùng cùng đăng nhập lúc 9 giờ có thể tạo 20 giao dịch/phút, trong khi một batch chạy nền tạo 2.000 bản ghi/phút. Hai loại tải có tác động rất khác nhau lên API, cơ sở dữ liệu, khóa bản ghi và tốc độ phản hồi.

### 10.3. Nghiệm thu và hỗ trợ vận hành

Trong SIT/UAT, kiểm thử **tính đúng quy trình liên phòng ban** bằng các luồng và dữ liệu đại diện. Kiểm thử hiệu năng dùng hồ sơ tải riêng có mức đỉnh, độ dài cao điểm và điều kiện đo rõ ràng. Khi go-live, cần theo dõi cùng chỉ số để phát hiện chênh lệch với baseline. Trong hypercare, kiểm tra cả **hàng đợi, lỗi tích hợp, thời gian hoàn tất giao dịch và chất lượng số liệu**, không chỉ CPU hoặc thời gian mở trang.

## 11. Mẫu bảng tổng hợp hiện trạng bàn giao cho nhóm triển khai

Một hồ sơ đo lường cần đủ để các bên khác **tái hiện cách tính**.

| Mã | Quy trình / chỉ số | Kỳ và mẫu số | Kết quả / phân bố | Nguồn và độ tin cậy | Hệ quả thiết kế / việc tiếp theo |
| --- | --- | --- | --- | --- | --- |
| VOL-SO-01 | Đơn bán hàng hợp lệ tạo mới | 30 ngày lịch, 12 giờ hoạt động/ngày | 120.000 đơn; TB 4.000/ngày | Log giao dịch đã đối soát ID, minh họa | Đo tiếp dòng đơn và trạng thái xử lý |
| PEAK-SO-01 | Đỉnh ngày/giờ của đơn mới | Cùng kỳ trên | 8.400 đơn/ngày; 1.050 đơn/giờ | Gộp từ log theo múi giờ thống nhất, minh họa | Lập tải thử theo giờ và burst 5 phút |
| DETAIL-SO-01 | Dòng hàng/đơn | Cùng tập 120.000 đơn | 540.000 dòng; TB 4,5 dòng/đơn | Quan hệ chi tiết đơn, minh họa | Kiểm tra dòng/đơn của ngày đỉnh |
| TIME-APP-01 | Thời gian phê duyệt yêu cầu mua | 100 trường hợp hoàn tất | P50 18; P90 42; P95 55 phút | Event log mẫu, minh họa | Tách chờ và thao tác, kiểm tra SLA theo ca |

Các con số trên là **dữ liệu giả định của bài học**. Dự án thực tế phải thêm chủ sở hữu, đường dẫn trích xuất, ngày lấy dữ liệu, phiên bản quy tắc lọc, số lượng thiếu/sai và trạng thái ký xác nhận.

### Mức tin cậy kết quả

Có thể dùng ba mức để quản trị:

- **Cao:** Nguồn đầy đủ, được đối soát, định nghĩa ổn định và bao phủ đúng cao điểm.
- **Trung bình:** Có log/giao dịch đáng tin nhưng còn thiếu một số kênh, thời đoạn hoặc ngoại lệ; có cách bù và ghi giả định.
- **Thấp:** Chủ yếu ước lượng từ phỏng vấn hay mẫu rất ngắn; cần xác minh trước khi chốt cam kết tải hoặc mốc chuyển đổi.

Mức độ tin cậy phải có **lý do**, tránh gán “cao” cho mọi số liệu chỉ vì đã xuất được từ hệ thống.

## 12. Kiểm soát chất lượng số liệu và sai lệch khi khảo sát

| Sai lệch | Hậu quả | Cách kiểm tra |
| --- | --- | --- |
| Chỉ lấy một tuần bình thường | Bỏ sót mùa cao điểm, ngày chốt sổ, backlog sau nghỉ | Mở rộng kỳ, đối chiếu lịch kinh doanh và lịch kế toán |
| Chia tổng đơn cho ngày lịch nhưng gọi là ngày làm việc | Dự báo thấp/sai tải vận hành | Ghi rõ mẫu số, số ngày thực sự hoạt động |
| Đếm retry/API call thành đơn mới | Phóng đại đơn nghiệp vụ và gây sai dự báo | Tách business ID, event ID, correlation ID và lần thử |
| Loại hết đơn lỗi/hủy | Bỏ qua tải phát sinh từ xử lý lại, lỗi và kiểm soát | Tách chỉ số nghiệp vụ hiệu lực với chỉ số xử lý hệ thống |
| Chỉ đo trung bình thời gian | Không thấy đuôi chậm, vi phạm SLA | Theo dõi phân vị và tỷ lệ vượt ngưỡng |
| Cộng các P95 của nhiều bước | Ước lượng sai P95 toàn quy trình | Ghép từng case và tính phân vị end-to-end độc lập |
| So sánh thời gian xuyên hệ thống có đồng hồ lệch | Thời lượng âm, sai thứ tự bước | Kiểm tra đồng bộ thời gian, chuẩn hóa múi giờ, đánh dấu ngoại lệ |
| Lấy thời gian click làm lead time | Bỏ qua thời gian chờ người và dữ liệu | Ghép sự kiện tạo, nhận, xử lý, duyệt, hoàn thành |
| Đo số người dùng đăng nhập làm giao dịch/giây | Thiết kế tải sai | Đo số request/giao dịch thực và thời gian xử lý đồng thời |
| Không tách dữ liệu của công ty/chi nhánh | Mất đỉnh cục bộ và bất đồng quy trình | Phân tầng dữ liệu trước khi tổng hợp |
| Không kiểm tra tháng vừa đổi hệ thống | So sánh hai cách đếm hoặc hai luồng khác nhau | Gắn mốc thay đổi nghiệp vụ và chuẩn hóa định nghĩa |
| Chỉ nêu “hệ thống chậm” | Không xác định được nguyên nhân | Đo response time, queue, lỗi, lưu lượng và bước nghiệp vụ |

### Kiểm tra tính đầy đủ và đối soát

Trong mỗi nguồn, nên ghi tổng bản ghi, số thiếu timestamp/ID, số bản ghi trùng, số bản ghi lỗi và số bị loại sau lọc, cùng lý do loại. Đối chiếu theo ngày/tháng với báo cáo nghiệp vụ đã được owner tin cậy; khi chênh lệch cần điều tra khác biệt về thời điểm ghi sổ, trạng thái, hoàn/đảo và múi giờ. Dữ liệu chưa đối soát có thể dùng để **đặt câu hỏi**, nhưng không nên tự xem là cam kết đầu vào đã phê duyệt.

## 13. Bài tập thực hành: đọc đúng khối lượng và thời gian

**Bối cảnh độc lập với ví dụ mục 8:** Một công ty mua hàng và nhập kho vận hành trong **20 ngày làm việc** của tháng khảo sát. Dữ liệu đã được chủ quy trình xác nhận:

- Có **24.000 yêu cầu mua hàng mới**, trong đó **1.200 yêu cầu bị hủy trước khi duyệt**.
- Có **30.000 lần gửi thông điệp tích hợp**, trong đó **4.000 lần là retry** của các thông điệp trước đó; số còn lại cần kiểm tra ID nghiệp vụ để xác định có phải mỗi thông điệp tương ứng một yêu cầu mới hay không.
- Ngày có yêu cầu mua hàng mới nhiều nhất ghi nhận **1.800 yêu cầu**.
- Trong một giờ bận nhất phát sinh **420 yêu cầu mua hàng mới**.
- Một yêu cầu mẫu bắt đầu lúc **10:00**, được nhân viên xử lý **10:10–10:16**, chờ duyệt **10:16–10:40**, được phê duyệt **10:40–10:44**.

**Câu hỏi:**

1. Tính số yêu cầu mua mới bình quân theo ngày làm việc và hệ số đỉnh ngày.
2. Tính tỷ lệ yêu cầu bị hủy trên tổng yêu cầu mới. Có nên trừ số hủy khi đo khối lượng tạo mới không?
3. Tính thời gian end-to-end, touch time và waiting time của yêu cầu mẫu, với giả định các khoảng đã ghi bao trùm toàn bộ thời gian.
4. Giải thích vì sao không thể kết luận có 26.000 yêu cầu mua hàng mới từ 30.000 thông điệp trừ 4.000 retry.
5. Đề xuất hai số đo cần lấy thêm trước khi thiết kế tải cho tích hợp và phê duyệt.

### Đối chiếu kết quả

1. Bình quân ngày làm việc = \(24.000/20=\mathbf{1.200}\) yêu cầu/ngày; hệ số đỉnh ngày = \(1.800/1.200=\mathbf{1{,}5}\).
2. Tỷ lệ hủy = \(1.200/24.000=\mathbf{5\%}\). Khi đo **yêu cầu mới tạo**, vẫn tính đủ 24.000 vì những yêu cầu bị hủy từng phát sinh công việc; khi đo **yêu cầu còn hiệu lực** mới có thể báo riêng \(24.000-1.200=\mathbf{22.800}\), tùy định nghĩa.
3. Lead time = 10:44 – 10:00 = **44 phút**; touch time = 6 phút kiểm tra + 4 phút duyệt = **10 phút**; thời gian chờ = 10 phút đầu + 24 phút chờ duyệt = **34 phút**.
4. \(30.000-4.000=26.000\) là **lần gửi không bị gắn cờ retry theo log đã cho**, chưa đủ để kết luận có 26.000 yêu cầu nghiệp vụ mới: có thể có nhiều sự kiện cho một yêu cầu, cập nhật/hủy, bản ghi trùng hoặc thông điệp cho đối tượng khác. Cần đối chiếu với business ID và event type.
5. Ví dụ: phân phối lượng gửi API theo cửa sổ 5 phút và tỷ lệ retry/lỗi theo thời điểm; số yêu cầu chờ phê duyệt, P95 lead time, số người có quyền duyệt đồng thời tại giờ cao điểm. Các câu trả lời khác cũng đúng nếu đo được một rủi ro thiết kế cụ thể.

## 14. Quy trình thực hiện khảo sát theo nhịp dự án

Một nhóm dự án có thể triển khai theo trình tự sau:

~~~mermaid
flowchart TD
    A["Xác nhận quy trình, đơn vị và chỉ số cần đo"] --> B["Thống nhất từ điển dữ liệu và kỳ khảo sát"]
    B --> C["Trích xuất log, giao dịch và quan sát thao tác"]
    C --> D["Làm sạch, đối soát và xác nhận mức tin cậy"]
    D --> E["Phân tích bình quân, phân vị, mùa vụ, đỉnh và tồn đọng"]
    E --> F["Tìm nguyên nhân nghẽn và phụ thuộc liên phòng ban"]
    F --> G["Chốt baseline với process owner và IT"]
    G --> H["Đề xuất NFR, sizing, test và kế hoạch cutover"]
    H --> I["Thẩm định bằng SIT/UAT và kiểm thử tải"]
    I --> J["Theo dõi so sánh khi go-live và hypercare"]
~~~

**Phân công tối thiểu**:

| Vai trò | Trách nhiệm |
| --- | --- |
| Business analyst/Process owner | Chốt đơn vị giao dịch, quy trình, điểm bắt/kết thúc và cách hiểu ngoại lệ |
| Nhóm hệ thống nguồn/IT | Cung cấp trích xuất, schema/log, cách đếm, timestamp và giải thích lỗi |
| Nhóm dữ liệu | Kiểm tra ID, mapping, trùng lặp, thiếu, đối soát và tính nhất quán |
| Kiến trúc/nhóm tích hợp | Chuyển hồ sơ tải thành câu hỏi thiết kế API, batch, middleware và giám sát |
| Nhóm kiểm thử/đối tác ERP | Dùng baseline lập kịch bản SIT/UAT và kiểm thử hiệu năng có điều kiện |
| PM/PMO | Theo dõi phụ thuộc, hạn, rủi ro và chấp thuận baseline đúng thẩm quyền |

Nếu thiếu dữ liệu mùa cao điểm hoặc log không đủ để đo thời gian, ghi **assumption/risk** có owner và ngày kiểm chứng. Đừng chọn cấu hình máy chủ hay hứa tiến độ cutover dựa trên con số không có bằng chứng mà không đánh dấu giới hạn.

## 15. Checklist nghiệm thu kết quả khảo sát hiện trạng

- [ ] Đã xác định rõ đối tượng giao dịch, trạng thái, mốc thời gian, đơn vị tính và mẫu số.
- [ ] Đã phân biệt giao dịch nghiệp vụ, dòng chứng từ, API event, retry, lỗi và giao dịch hủy.
- [ ] Đã chọn kỳ khảo sát bao phủ mùa vụ/chu kỳ tài chính có liên quan, hoặc nêu giới hạn khi chưa đủ.
- [ ] Có số liệu theo tháng/tuần/ngày/giờ và cửa sổ ngắn hơn khi luồng có burst.
- [ ] Có mức bình quân, phân vị, đỉnh, thời lượng kéo dài cao điểm, mức tăng trưởng dự báo và nguồn giả định.
- [ ] Có số liệu thời gian end-to-end, thao tác, chờ, máy xử lý và làm lại theo từng quy trình quan trọng.
- [ ] Các mốc thời gian đã được kiểm tra múi giờ, đồng bộ đồng hồ và quy tắc giờ làm việc.
- [ ] Có thống kê lỗi, bản ghi thiếu, bản ghi trùng, ngoại lệ và kết quả đối soát với nguồn nghiệp vụ.
- [ ] Có phân tích theo pháp nhân, kho, kênh, loại đơn, số dòng và vai trò khi tác động tải khác nhau.
- [ ] Đã nhận diện điểm nghẽn, backlog, phụ thuộc giữa các bộ phận và việc không thể giải quyết chỉ bằng phần mềm.
- [ ] Kết quả có owner, nguồn, công thức, kỳ, mức tin cậy và phê duyệt của người sở hữu quy trình.
- [ ] Những giới hạn dữ liệu còn mở đã có kế hoạch xác minh; không biến giả định thành cam kết không có kiểm chứng.
- [ ] Đã liên kết baseline với fit-gap, phạm vi đối tác, NFR, kế hoạch di chuyển dữ liệu, SIT/UAT, kiểm thử tải và cutover.
- [ ] Có phương án đo lại sau go-live/hypercare bằng cùng định nghĩa chỉ số để đánh giá kết quả.

**Kết quả học tập cần đạt:** Người khảo sát không chỉ biết doanh nghiệp xử lý bao nhiêu giao dịch, mà còn chứng minh được **khối lượng phát sinh ở đâu, khi nào lên đỉnh, kéo dài bao lâu, giao dịch phải chờ ở bước nào và dữ liệu có đủ tin cậy để ra quyết định hay chưa**. Đường cơ sở này giúp lựa chọn và triển khai ERP theo điều kiện vận hành thực tế, kiểm chứng được năng lực tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.
