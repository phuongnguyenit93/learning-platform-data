# Chọn phân tích nhúng theo độ mới và quyền truy nguồn

> Chọn phân tích nhúng khi quyết định nghiệp vụ cần dựa trên trạng thái hiện tại trong SAP S/4HANA và người dùng cần đi từ số tổng hợp đến chứng từ để xử lý. Tuy nhiên, “nhúng” không tự bảo đảm số đang hiển thị vừa được làm mới, cũng không cấp thêm quyền xem chứng từ: cả độ mới và quyền truy nguồn đều phải có bằng chứng kiểm thử.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chuyển yêu cầu “báo cáo realtime” thành thời điểm đo, điều kiện làm mới và ngưỡng nghiệm thu có thể kiểm chứng.
- Phân biệt quyền mở ứng dụng phân tích, quyền đọc dữ liệu và quyền mở chứng từ nguồn.
- Chọn phân tích nhúng cho một nhu cầu vận hành cụ thể, đồng thời nhận ra nhu cầu cần kho lịch sử hoặc xử lý ngoài hệ thống giao dịch.
- Thiết kế phép đối chiếu giữa số tổng hợp, tập dòng chi tiết và chứng từ trong cùng phạm vi quyền.
- Lập hồ sơ lựa chọn gồm định nghĩa chỉ tiêu, nguồn dữ liệu, ma trận quyền và các ca thử dương tính lẫn âm tính.

## 1. Bối cảnh và sản phẩm cần bàn giao

Sản phẩm cuối không chỉ là một màn hình có biểu đồ. Đó là một quyết định có thể giải thích: **vì sao dùng phân tích nhúng, số nào được coi là đủ mới, ai được nhìn đến đâu và bằng cách nào xác nhận số liệu**.

## 2. Phân tích nhúng giải quyết nhu cầu nào?

Trong phạm vi bài này, phân tích nhúng là phân tích gắn với dữ liệu và quy trình của SAP S/4HANA. Mô hình CDS cung cấp ý nghĩa nghiệp vụ cho dữ liệu; truy vấn phân tích và ứng dụng tiêu thụ giúp người dùng xem chỉ tiêu, chia nhỏ theo chiều phân tích và chuyển sang công việc cần xử lý. SAP mô tả khả năng xây dựng mô hình đa chiều và đánh giá trên dữ liệu nghiệp vụ cập nhật, đồng thời phân biệt phương án nhúng với phương án side-by-side. [SAP Help: Analytical Use Cases – Initial Considerations](https://help.sap.com/docs/abap-cloud/abap-cloud/analytical-programming-model-aspect).

Ví dụ phù hợp:

- Nhân viên công nợ xem số dư hiện tại của một khách hàng trước khi liên hệ thu hồi nợ.
- Người phụ trách giao hàng xem danh sách đơn cần xử lý và mở đúng đối tượng nghiệp vụ để làm rõ nguyên nhân.
- Kế toán tìm từ số tổng hợp đến các dòng chứng từ đang tạo nên chênh lệch.

Các ví dụ đều có vòng lặp **quan sát → xác định đối tượng → kiểm tra chứng từ → hành động được phép → quan sát lại**. Một báo cáo chỉ để tải Excel vào cuối tuần có thể không cần vòng lặp này.

Không đồng nhất phân tích nhúng với mọi màn hình đặt trong SAP Fiori launchpad. Một ứng dụng có thể hiển thị nội dung từ nơi khác; cần xác minh đường dữ liệu thực tế. Ngược lại, việc giao diện nằm ngoài hệ thống cũng chưa đủ để kết luận dữ liệu đã được sao chép. Quyết định phải dựa vào nguồn, cơ chế truy vấn và yêu cầu nghiệp vụ, không dựa vào vị trí của biểu đồ.

### 2.1. Bốn điều kiện nên kiểm tra trước khi chọn

| Điều kiện | Câu hỏi cần trả lời | Bằng chứng tối thiểu |
|---|---|---|
| Nhu cầu vận hành | Ai phải quyết định hoặc xử lý điều gì ngay sau khi đọc? | Một tình huống công việc cụ thể |
| Độ mới | Thay đổi nghiệp vụ nào phải nhìn thấy, trong bao lâu? | Ca thử từ giao dịch đã commit đến kết quả hiển thị |
| Truy nguồn | Cần đến mức công ty, khách hàng, dòng hay chứng từ? | Đường điều hướng và khóa định danh đúng |
| Khả năng vận hành | Truy vấn có đáp ứng tải và phạm vi được chấp thuận? | Đo tại bộ lọc, khối lượng và số người dùng đại diện |

Nếu chưa trả lời được một hàng, chưa đủ căn cứ để kết luận “phân tích nhúng đáp ứng”. Có thể lập một thử nghiệm có giới hạn thay vì hứa trước.

## 3. Độ mới: đo thay đổi nào, tính từ thời điểm nào?

### 3.1. Tách bốn mốc thời gian

Một báo cáo cần phân biệt:

1. **Thời điểm nghiệp vụ:** ngày chứng từ, ngày hạch toán hoặc thời điểm sự kiện thực tế, tùy chỉ tiêu.
2. **Thời điểm thay đổi đã commit trong nguồn:** thay đổi đã được lưu thành công và có thể được một truy vấn phù hợp đọc thấy.
3. **Thời điểm thực thi truy vấn:** lúc hệ thống lấy tập kết quả phục vụ báo cáo.
4. **Thời điểm hiển thị hoặc ra quyết định:** lúc người dùng thực sự nhìn số và dùng nó.

Một thanh toán có ngày hạch toán hôm qua nhưng được nhập và commit hôm nay vẫn là một thay đổi mới đối với báo cáo hiện tại. Lấy “ngày hạch toán mới nhất” làm thời điểm làm mới sẽ không phát hiện đúng tình huống này.

Để kiểm thử một thay đổi được kiểm soát, có thể dùng:

```text
Độ trễ nhìn thấy thay đổi = thời điểm hiển thị kết quả có thay đổi
                           - thời điểm thay đổi được commit thành công

Thời gian phản hồi truy vấn = thời điểm nhận đủ kết quả
                             - thời điểm gửi truy vấn
```

Đây là định nghĩa đo của dự án, không phải SLA mặc định do SAP cam kết. Phải ghi rõ cách thu thập từng mốc, múi giờ, độ chính xác của đồng hồ và thế nào là “có thay đổi”.

### 3.2. “Dữ liệu trực tiếp” không có nghĩa một tab luôn tự cập nhật

Đường truy vấn trực tiếp có thể loại bỏ việc chờ một lô sao chép ở giữa, nhưng một kết quả đã được trả về vẫn có thể nằm nguyên trên màn hình. Cơ chế làm mới, trạng thái bộ lọc và hành vi của ứng dụng tiêu thụ quyết định khi nào có lần truy vấn tiếp theo.

Vì vậy, hồ sơ yêu cầu cần ghi riêng:

- Được làm mới thủ công hay tự động? Khi nào người dùng phải làm mới lại?
- Nhãn thời gian phản ánh thời điểm chạy truy vấn hay thời điểm lấy dữ liệu nguồn? Không gắn nhãn “cập nhật lúc” cho giờ mở trang nếu truy vấn chưa thực thi thành công.
- Khi làm mới lỗi, giữ số cũ kèm cảnh báo hay chặn quyết định nghiệp vụ?
- Có dữ liệu đầu vào chỉ xuất hiện sau một bước xử lý khác, chẳng hạn giao diện nhập liệu hoặc tác vụ nghiệp vụ chưa hoàn tất không?
- Bộ lọc, biến truy vấn, ngày chốt và phiên bản chỉ tiêu có được giữ nguyên khi làm mới không?

Phân tích nhúng cũng không biến trạng thái hiện tại thành ảnh chụp lịch sử. Câu hỏi “số dư hiện tại là bao nhiêu?” khác với “vào đúng thời điểm khóa sổ tháng trước, người duyệt đã thấy số nào?”. Vế sau cần định nghĩa tái lập hoặc lưu lịch sử riêng.

### 3.3. Ví dụ hợp đồng độ mới

| Thuộc tính | Yêu cầu minh họa |
|---|---|
| Thay đổi cần nhận diện | Một khoản thu mới đã commit trong SAP S/4HANA và thuộc bộ lọc báo cáo |
| Cách kích hoạt | Người dùng thực hiện thao tác làm mới được ứng dụng hỗ trợ |
| Ngưỡng nhìn thấy | Không quá 45 giây từ commit đến kết quả hiển thị có khoản thu |
| Ngưỡng phản hồi | Không quá 3 giây cho phạm vi kiểm thử đã thống nhất |
| Phạm vi | Một mã công ty, tối đa 500 khách hàng trong bộ dữ liệu thử |
| Khi lỗi | Hiển thị lần truy vấn thành công gần nhất; không giả vờ số cũ là số mới |

Các số 45 giây, 3 giây và 500 khách hàng là giả định học tập để viết tiêu chí, không phải thông số hiệu năng của sản phẩm. Khi triển khai phải thay bằng yêu cầu và kết quả đo thực tế.

## 4. Quyền truy nguồn là một chuỗi kiểm soát

Có ba câu hỏi khác nhau:

| Lớp | Ví dụ câu hỏi | Điều không được suy diễn |
|---|---|---|
| Mở ứng dụng hoặc chạy truy vấn | Người dùng có được chạy báo cáo này không? | Có tile không đồng nghĩa được xem mọi dòng |
| Đọc dữ liệu phân tích | Người đó được thấy mã công ty, khách hàng, chỉ tiêu nào? | Bộ lọc giao diện không thay thế kiểm soát quyền ở phía cung cấp dữ liệu |
| Mở đối tượng nguồn | Người đó có được xem chứng từ hoặc thực hiện thao tác đích không? | Thấy số tổng hợp không tự cấp quyền đọc hoặc sửa chứng từ |

Trong kịch bản thêm custom query qua InA vào review booklet của SAP S/4HANA Cloud Public Edition, tài liệu SAP phân biệt quyền khởi chạy query với kiểm soát dữ liệu bằng DCL tại CDS. Đây là lý do phải kiểm tra cả quyền chạy lẫn phạm vi dữ liệu, thay vì chỉ chụp ảnh tile đã xuất hiện. Cách cấu hình cụ thể phải đối chiếu đúng phiên bản và kiểu triển khai; không áp dụng nguyên các bước này cho mọi ứng dụng nhúng. [SAP Help: Adding Custom Queries Using an InA Service](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/c94b2ea05d11475f86dfc3aeeff6c28e.html).

Không mặc định rằng mọi view tùy chỉnh sẽ tự thừa hưởng đầy đủ mọi hạn chế của bảng hoặc view bên dưới. Nhóm triển khai cần xác minh kiểm soát quyền trên đường truy cập thực tế và các nguồn được tiêu thụ. Bài này không yêu cầu bỏ kiểm tra quyền, truy cập trực tiếp bảng để “né lỗi”, hay cấp quyền quản trị cho người dùng thử.

### 4.1. Truy nguồn cần đúng khóa, không chỉ có nút bấm

Một liên kết chỉ truyền số chứng từ có thể chưa đủ để xác định duy nhất đối tượng. Ví dụ chứng từ kế toán thường cần ngữ cảnh mã công ty và năm tài chính cùng số chứng từ; khóa dòng còn cần thông tin dòng tương ứng.

Hồ sơ truy nguồn nên ghi:

- Chỉ tiêu và mức chi tiết thấp nhất cho phép.
- Khóa định danh đối tượng nguồn và trường truyền qua điều hướng.
- Ứng dụng đích, quyền đọc cần có và quyền thao tác nếu có.
- Bộ lọc hoặc ngữ cảnh nào được giữ lại khi chuyển màn hình.
- Hành vi mong đợi khi thiếu quyền: không hiển thị lựa chọn không hợp lệ hoặc từ chối an toàn theo thiết kế đã duyệt.
- Trường dữ liệu nào được phép xuất ra ngoài màn hình; không dùng xuất file như cách vượt quyền truy nguồn.

Đường điều hướng phải được xác minh ở đúng edition, release và ứng dụng. Không coi một URL tự ghép hoặc một tên app trong tài liệu chung là bằng chứng nó đang hoạt động tại hệ thống đích.

### 4.2. Số tổng và chứng từ không luôn cùng phạm vi quyền

Có trường hợp quản lý được phép xem tổng theo công ty nhưng không được xem chi tiết khách hàng. Đây có thể là một chính sách đúng. Khi ấy phải ghi rõ báo cáo chỉ hỗ trợ theo dõi tổng, không hứa đường tự đối chiếu đến mọi chứng từ cho người đó.

Ngược lại, nếu yêu cầu công việc bắt buộc nhân viên tự điều tra từng dòng mà họ không có quyền vào nguồn, giải pháp chưa hoàn thành. Không xử lý bằng cách cấp thêm quyền ngoài phê duyệt. Cần một quy trình chuyển tiếp cho người được phép, hoặc điều chỉnh vai trò theo quy trình quản trị quyền.

## 5. Luồng lựa chọn và kiểm chứng

```mermaid
flowchart TD
    A[Nhận nhu cầu quyết định vận hành] --> B[Xác định chỉ tiêu và độ mới cần có]
    B --> C[Kiểm tra CDS query và ứng dụng phù hợp]
    C --> D[Kiểm tra quyền đọc dữ liệu]
    D --> E[Kiểm tra điều hướng và quyền chứng từ]
    E --> F[Đo độ mới và hiệu năng với người dùng đại diện]
    F --> G{Đạt toàn bộ điều kiện bắt buộc?}
    G -->|Có| H[Chọn phân tích nhúng và lưu bằng chứng]
    G -->|Chưa| I[Chỉnh phạm vi hoặc đánh giá phương án khác]
```

SAP cung cấp các công cụ khám phá view, query và các dạng ứng dụng phân tích. Khi khảo sát, có thể bắt đầu từ nội dung chuẩn và kiểm tra khoảng trống trước khi đề nghị xây mới. Không phải mọi loại ứng dụng hoặc khả năng mở rộng đều có mặt như nhau ở mọi hệ thống. [SAP Learning: Describing Embedded Analytics](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition/describing-embedded-analytics_bd89eeb8-5bb6-43a7-a8aa-906a4d32a3c4).

### 5.1. Ma trận lựa chọn ngắn

| Nhu cầu | Nhận định ban đầu | Việc phải chứng minh |
|---|---|---|
| Xem công nợ hiện tại trong một S/4HANA, mở chứng từ để xử lý | Ứng viên tốt cho phân tích nhúng | Định nghĩa số dư, độ mới, quyền và đường truy nguồn |
| Theo dõi xu hướng nhiều năm, giữ nguyên số từng lần khóa sổ | Không chọn chỉ vì dữ liệu gốc nằm trong S/4HANA | Cơ chế lịch sử, tái lập và lưu phiên bản |
| Hợp nhất chỉ tiêu nhiều ERP và nguồn ngoài SAP | Phải đánh giá kiến trúc tích hợp | Định danh, đồng nhất ngữ nghĩa và kiểm soát dữ liệu nhiều nguồn |
| Lập kế hoạch và nhiều phiên bản giả định | Không đồng nhất với báo cáo vận hành hiện tại | Cơ chế kế hoạch, phiên bản và ghi ngược nếu cần |
| Một người chỉ được xem tổng, người khác điều tra chứng từ | Có thể dùng các trải nghiệm phân quyền khác nhau | Chính sách tổng/chi tiết và quy trình chuyển tiếp |

Datasphere, BW/4HANA, Business Data Cloud và SAP Analytics Cloud là những thành phần cần được xem xét trong bức tranh lớn hơn khi có yêu cầu tích hợp, lịch sử, sản phẩm dữ liệu hoặc kế hoạch. Bài này chỉ chốt điều kiện chọn nhúng, không suy ra rằng phải bổ sung tất cả các thành phần đó khi một điều kiện không đạt.

## 6. Sản phẩm mẫu: số dư công nợ hiện tại và quyền xem chứng từ

### 6.1. Đề bài và giả định

Công ty giả lập Minh An dùng một hệ thống SAP S/4HANA. Nhân viên thu hồi công nợ cần xem **số dư công nợ ròng hiện tại của khách hàng A theo mã công ty**, sau đó mở chứng từ được phép để làm rõ các khoản liên quan.

Giả định phục vụ bài học:

- Đơn vị tiền: triệu VND; không trộn nhiều đồng tiền và không thực hiện quy đổi.
- Tập dữ liệu gồm các khoản mục công nợ đang mở ở thời điểm truy vấn, theo cùng định nghĩa nghiệp vụ đã được kế toán chấp thuận.
- Hóa đơn là số dương; ghi giảm và khoản thu chưa phân bổ trong tập dữ liệu minh họa là số âm.
- Đây là số dư ròng, **không phải** chỉ tiêu “tổng hóa đơn quá hạn” hoặc “số lượng hóa đơn chưa thanh toán”. Không thay chỉ tiêu giữa các màn hình.
- Mã và số tiền dưới đây là dữ liệu giả lập, không phải cấu hình hoặc số liệu của khách hàng thực.

Tại 09:00:

| Công ty | Đối tượng minh họa | Loại khoản mục | Số tiền có dấu |
|---|---|---|---:|
| 1000 | INV-A1 | Hóa đơn | 150 |
| 1000 | INV-A2 | Hóa đơn | 80 |
| 1000 | CR-A1 | Ghi giảm | -20 |
| 1000 | PAY-A1 | Khoản thu chưa phân bổ | -40 |
| 2000 | INV-B1 | Hóa đơn thuộc phạm vi khác | 70 |

Số dư công ty 1000 là `150 + 80 - 20 - 40 = 170`. Tổng hai công ty là `170 + 70 = 240`.

Tên đối tượng trong bảng chỉ giúp theo dõi bài toán. Khi kiểm thử hệ thống, phải dùng khóa chứng từ thực tế đầy đủ, không dùng nhãn `INV-A1` để kết luận có thể điều hướng.

### 6.2. Ma trận quyền đã được giả định phê duyệt

| Người dùng thử | Phạm vi báo cáo | Quyền nguồn | Kỳ vọng |
|---|---|---|---|
| THU_1000 | Công ty 1000 | Đọc các chứng từ công ty 1000 thuộc nhiệm vụ | Thấy 170 và truy đến nguồn được phép |
| QUAN_LY_TONG | Tổng công ty 1000 và 2000 | Không có quyền chi tiết chứng từ | Thấy 240 ở mức tổng được phép; không mở chi tiết |
| NGOAI_PHAM_VI | Không được chạy báo cáo | Không có quyền nguồn | Bị từ chối theo thiết kế |

Bảng này là yêu cầu quyền cho tình huống, không tuyên bố rằng chỉ cấp một role tên như trên sẽ tự tạo ra mọi hành vi. Nhóm phân quyền phải ánh xạ yêu cầu sang cấu hình hệ thống và kiểm thử.

### 6.3. Kiểm tra độ mới bằng một sự kiện có kiểm soát

Một khoản thu mới 30 triệu VND của công ty 1000 được commit lúc 09:02:10. Khoản này thuộc tập số dư hiện tại và mang dấu âm. Sau sự kiện:

```text
Công ty 1000: 170 - 30 = 140 triệu VND
Tổng hai công ty: 240 - 30 = 210 triệu VND
```

Kế hoạch thử là cho THU_1000 làm mới; ghi nhận truy vấn lúc 09:02:37 và hiển thị kết quả lúc 09:02:40. Nếu kết quả có khoản thu mới và số dư 140 thì độ trễ quan sát là 30 giây, nằm trong ngưỡng giả định 45 giây.

Đây là **kết quả kỳ vọng của ca thử**, chưa phải kết quả đo trên một tenant thật. Một màn hình còn 170 từ lần truy vấn 09:00 chưa đủ để khẳng định dữ liệu nguồn sai; phải xác minh đã thực thi lần làm mới mới và không có bộ lọc loại khoản thu.

### 6.4. Đối chiếu theo đúng chuỗi

1. Đăng nhập bằng THU_1000, không dùng tài khoản quản trị thay thế.
2. Chạy báo cáo với công ty 1000, khách hàng A, đồng tiền VND và cùng định nghĩa số dư.
3. Kiểm tra số tổng 140 sau sự kiện; lưu tập dòng cấu thành cùng thời điểm truy vấn.
4. Kiểm tra các dòng chi tiết cộng ra 140, không lặp do ghép dữ liệu nhiều-một bị sai.
5. Mở một chứng từ được phép bằng đầy đủ khóa; so sánh số tiền, dấu, công ty và trạng thái với dòng tương ứng.
6. Thử một chứng từ của công ty 2000 bằng tài khoản không được phép. Kỳ vọng bị từ chối, không lộ nội dung ngoài phạm vi.
7. Chạy lại bằng QUAN_LY_TONG: kỳ vọng tổng 210 nhưng không tự động mở được chứng từ chi tiết.

Trong môi trường đang thay đổi liên tục, hai lần truy vấn cách nhau có thể ra hai số hợp lệ. Khi đối chiếu, ghi rõ thời điểm và các sự kiện phát sinh giữa hai lần; nếu cần số cố định để điều tra, thống nhất cách giữ bộ dữ liệu thử hoặc cách tái lập có kiểm soát. Không kết luận chênh lệch chỉ từ hai ảnh chụp không cùng phạm vi và thời điểm.

### 6.5. Hồ sơ quyết định mẫu và phân tích thiết kế

Từ dữ liệu, ma trận quyền và chuỗi thử trên, nhóm có thể bàn giao hồ sơ sau. Đây là **hồ sơ kỳ vọng đã điền đủ cho bài toán giả lập**, không phải biên bản đã kiểm thử thành công trên hệ thống thật.

| Thành phần bàn giao | Nội dung chốt cho tình huống |
|---|---|
| Nhu cầu và người chấp nhận | Kế toán công nợ xác nhận định nghĩa số dư; nhân viên THU_1000 dùng số hiện tại để điều tra khoản mục và xử lý công việc được phép |
| Chỉ tiêu và phạm vi | Tổng số tiền có dấu của khoản mục mở, theo khách hàng A, mã công ty và VND; không dùng tổng hóa đơn thay cho số dư ròng |
| Phương án đề xuất | Phân tích nhúng trên nguồn S/4HANA của tình huống; chỉ chốt sau khi xác minh query, ứng dụng, đường điều hướng và tải đại diện |
| Kỳ vọng số liệu | Trước khoản thu mới: THU_1000 = 170, QUAN_LY_TONG = 240; sau khoản thu: tương ứng 140 và 210 triệu VND; các dòng trong phạm vi được phép phải cộng đúng tổng |
| Cổng độ mới và phản hồi | Khoản thu commit 09:02:10 phải xuất hiện trong kết quả hiển thị không muộn hơn 09:02:55; lần truy vấn đại diện phải đáp ứng ngưỡng phản hồi 3 giây đã giả định |
| Cổng truy nguồn | THU_1000 mở được chứng từ phù hợp của 1000 bằng khóa đầy đủ; truy cập chứng từ 2000 bị từ chối; QUAN_LY_TONG chỉ được xem tổng theo chính sách, kể cả qua xuất dữ liệu hoặc đường truy cập khác |
| Ngoại lệ làm mới lỗi | Nếu lần làm mới thất bại, không trình bày 170 như số mới đã xác nhận; chỉ hiển thị số cũ kèm thời điểm thành công gần nhất/cảnh báo theo chính sách đã duyệt và yêu cầu thử lại trước quyết định cần số mới |
| Bằng chứng và điều kiện chốt | Lưu bộ lọc, mốc commit/truy vấn/hiển thị, phép cộng dòng–tổng, khóa điều hướng và phản hồi quyền; ca chưa chạy là chưa kiểm chứng, ca bắt buộc không đạt thì chưa chấp nhận phương án |

Ba điểm phân tích giải thích thiết kế:

1. **Đo từ commit thay vì ngày hạch toán:** cùng một ngày nghiệp vụ có thể chứa thay đổi nhập muộn. Chốt sự kiện và các mốc đồng hồ giúp phân biệt dữ liệu chưa mới với truy vấn chỉ đang phản hồi chậm.
2. **Tách phạm vi tổng và chứng từ:** 210 là số đúng của người quản lý nhưng không phải lý do cấp quyền xem chi tiết. Cần kiểm soát dữ liệu thực sự theo ma trận, không chỉ ẩn nút drill-down; ca từ chối kiểm tra giới hạn thiết kế.
3. **Giữ ngữ nghĩa và grain khi đối chiếu:** lấy cả hóa đơn, ghi giảm và khoản thu theo đúng dấu để được 140. Ghép sai làm lặp dòng hoặc bỏ khoản âm sẽ sai chỉ tiêu dù màn hình vẫn tải nhanh và điều hướng được.

Nhánh biên cần thử riêng là hạch toán mới trong lúc đối chiếu: nếu nguồn đổi sau khi đã đọc tổng, phải ghi nhận thay đổi và chạy lại theo một phạm vi/thời điểm thống nhất hoặc bộ thử cố định, không sửa số chi tiết cho khớp ảnh chụp cũ.

### 6.6. Kết luận lựa chọn

Chọn phân tích nhúng cho nhu cầu của THU_1000 nếu các phép thử trên đạt yêu cầu và truy vấn đáp ứng tải đại diện. Lý do là nguồn nằm trong quy trình hiện tại, người dùng cần số mới để xử lý và có đường đọc chứng từ hợp lệ.

Không dùng cùng kết luận cho báo cáo “số mà ban giám đốc đã phê duyệt lúc khóa sổ tháng trước”. Báo cáo đó bổ sung yêu cầu lịch sử và bằng chứng phê duyệt; cần thiết kế riêng dù có thể dùng chung một phần ngữ nghĩa chỉ tiêu.

## 7. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả trong bài toán | Cách sửa cụ thể |
|---|---|---|
| Gọi mọi số trên màn hình là realtime | Nhân viên hành động theo số 170 đã cũ | Ghi thời điểm truy vấn thành công và điều kiện phải làm mới |
| Dùng bộ lọc công ty thay cho phân quyền | Người dùng có thể thay bộ lọc để đọc ngoài phạm vi | Kiểm thử kiểm soát quyền tại đường truy cập dữ liệu, không chỉ ở giao diện |
| Coi có quyền xem tổng là có quyền xem chứng từ | Lộ chi tiết hoặc hứa một luồng xử lý không chạy được | Tách quyền tổng, chi tiết và ứng dụng nguồn trong ma trận |
| Cộng hóa đơn nhưng bỏ ghi giảm và khoản thu | Kỳ vọng 230 thay vì số dư ròng 170 tại 09:00 | Chốt định nghĩa chỉ tiêu, loại khoản mục và quy ước dấu trước khi đối chiếu |
| Mở nguồn chỉ bằng số chứng từ | Có thể đến sai đối tượng hoặc không xác định duy nhất | Dùng đủ khóa theo đối tượng và kiểm tra ngữ cảnh được truyền |
| So sánh hai thời điểm như cùng một ảnh chụp | Gọi một khoản thu mới là lỗi lệch số | Lưu mốc truy vấn và danh sách thay đổi giữa hai lần đọc |
| Kiểm thử bằng tài khoản toàn quyền | Bỏ sót lỗi của người dùng vận hành | Dùng tài khoản đại diện và ca thử bị từ chối có chủ đích |

## 8. Bài thực hành

### Bài 1: Viết lại “báo cáo realtime”

Với nhu cầu THU_1000, viết một tiêu chí nghiệm thu gồm sự kiện bắt đầu đo, cách làm mới, kết quả cần thấy và giới hạn thời gian. Nêu riêng cách xử lý khi lần làm mới thất bại. Không chỉ viết “dữ liệu phải realtime”.

### Bài 2: Tính số và phạm vi

Dùng bảng lúc 09:00 và khoản thu mới 30 triệu. Tính số trước/sau của THU_1000 và QUAN_LY_TONG. Giải thích vì sao hai người có số khác nhau mà chưa phải lỗi.

### Bài 3: Thiết kế ca thử quyền âm tính

Lập ca thử cho THU_1000 cố mở chứng từ công ty 2000. Ghi tiền điều kiện, thao tác, kết quả an toàn mong đợi và bằng chứng phải lưu. Không lấy việc menu không hiện làm bằng chứng duy nhất rằng dữ liệu được bảo vệ.

### Bài 4: Thay đổi nhu cầu

Người phụ trách yêu cầu thêm biểu đồ 36 tháng và giữ nguyên số mỗi kỳ đã phê duyệt dù có hạch toán bổ sung sau đó. Viết nhận định kiến trúc: phần nào còn là nhu cầu vận hành hiện tại, phần nào đòi hỏi lịch sử hoặc tái lập. Không tự chọn một sản phẩm chỉ từ tên tính năng.

## 9. Câu hỏi tự kiểm tra

1. Vì sao thời gian phản hồi 2 giây không chứng minh báo cáo đã nhìn thấy giao dịch mới nhất?
2. Có tile ứng dụng và mở được báo cáo có đủ chứng minh quyền truy nguồn không?
3. Vì sao số 140 của THU_1000 và số 210 của QUAN_LY_TONG đều có thể đúng?
4. Một khoản hạch toán có ngày hôm qua nhưng commit hôm nay ảnh hưởng thế nào đến kiểm tra độ mới?
5. Khi nào phải tách yêu cầu ảnh chụp lịch sử khỏi báo cáo phân tích nhúng hiện tại?

## 10. Đáp án gợi ý

<details>
<summary>Gợi ý bài thực hành</summary>

**Bài 1:** Bắt đầu từ commit thành công của khoản thu thuộc phạm vi; sau thao tác làm mới phải thấy khoản thu trong tập kết quả và số dư giảm tương ứng trong tối đa 45 giây theo giả định. Ghi riêng ngưỡng phản hồi truy vấn. Nếu lỗi, thể hiện số cũ và thời điểm thành công gần nhất theo chính sách, không gắn nhãn mới cho kết quả cũ.

**Bài 2:** THU_1000 thấy 170 rồi 140. QUAN_LY_TONG thấy 240 rồi 210. Chênh 70 là phạm vi công ty 2000 được phép ở mức tổng của người quản lý, không phải một khoản bị mất trong cùng tập dữ liệu.

**Bài 3:** Dùng tài khoản THU_1000 đã xác nhận chỉ có phạm vi 1000; thử đường điều hướng hoặc đường truy cập đích hợp lệ trong môi trường kiểm thử với khóa chứng từ 2000 đã được chuẩn bị. Kỳ vọng từ chối và không trả nội dung chứng từ. Lưu danh tính thử, vai trò/phạm vi đã duyệt, khóa đối tượng, thao tác và phản hồi; không lưu dư dữ liệu nhạy cảm. Nếu chỉ ẩn menu nhưng truy cập trực tiếp vẫn đọc được, ca thử không đạt.

**Bài 4:** Luồng điều tra số dư hiện tại vẫn có thể dùng nhúng nếu qua các cổng kiểm tra. Giữ số từng kỳ sau phê duyệt là yêu cầu lịch sử/phiên bản riêng; cần đánh giá lưu ảnh chụp hoặc cơ chế tái lập, dữ liệu đầu vào, thời điểm chốt và kiểm soát thay đổi. Chưa đủ dữ kiện để kết luận phải dùng Datasphere, BW/4HANA hay sản phẩm nào khác.

</details>

<details>
<summary>Gợi ý câu hỏi tự kiểm tra</summary>

1. Hai giây chỉ đo một lần thực thi; kết quả có thể dựa trên lần đọc, bộ lọc hoặc tập dữ liệu chưa phản ánh thay đổi cần quan sát. Cần dấu vết của sự kiện đã commit trong kết quả.
2. Không. Quyền chạy, quyền đọc dữ liệu và quyền ứng dụng/chứng từ nguồn là các lớp cần kiểm chứng riêng.
3. Sau khoản thu, công ty 1000 còn 140 và công ty 2000 còn 70. Hai tài khoản có phạm vi tổng hợp khác nhau theo chính sách giả định.
4. Phải lấy commit làm mốc kiểm thử thay đổi mới nếu đó là sự kiện cần đo; không coi ngày hạch toán cũ là bằng chứng báo cáo đã cập nhật. Nó còn có thể làm thay đổi số hiện tại hoặc báo cáo quá khứ tùy định nghĩa truy vấn.
5. Khi phải tái hiện số ở một thời điểm chốt, giữ phiên bản đã duyệt hoặc phân biệt điều chỉnh hồi tố với số từng được công bố. Truy vấn trạng thái hiện tại không tự đáp ứng yêu cầu đó.

</details>

## 11. Checklist nghiệm thu quyết định

- [ ] Đã nêu người dùng, quyết định và hành động nghiệp vụ cụ thể.
- [ ] Đã chốt chỉ tiêu, cấp chi tiết, dấu, tiền tệ và phạm vi thời gian.
- [ ] Đã xác minh nguồn, query và ứng dụng ở đúng hệ thống/phiên bản.
- [ ] Đã tách độ trễ nhìn thấy thay đổi khỏi thời gian phản hồi truy vấn.
- [ ] Đã nêu cách làm mới và hành vi khi làm mới thất bại.
- [ ] Đã có ma trận quyền chạy, quyền dữ liệu và quyền nguồn.
- [ ] Đã kiểm tra khóa điều hướng và một chứng từ đúng phạm vi.
- [ ] Đã có ca thử từ chối ngoài phạm vi với tài khoản đại diện.
- [ ] Đã đối chiếu tổng với dòng chi tiết theo cùng ngữ nghĩa, thời điểm và quyền.
- [ ] Đã phân biệt nhu cầu hiện tại với lịch sử, đa nguồn và kế hoạch.
- [ ] Đã lưu tiêu chí, bằng chứng và khoảng trống chưa kiểm chứng; không ghi “đã đạt” cho ca thử chưa chạy.

## 12. Tài liệu tham khảo

1. [SAP Help – Analytical Use Cases: Initial Considerations](https://help.sap.com/docs/abap-cloud/abap-cloud/analytical-programming-model-aspect): mô hình phân tích ABAP CDS, dữ liệu nghiệp vụ cập nhật và lựa chọn nhúng/side-by-side.
2. [SAP Help – Adding Custom Queries Using an InA Service](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/c94b2ea05d11475f86dfc3aeeff6c28e.html): phân biệt quyền khởi chạy query và kiểm soát dữ liệu bằng DCL trong kịch bản được mô tả.
3. [SAP Learning – Describing Embedded Analytics](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition/describing-embedded-analytics_bd89eeb8-5bb6-43a7-a8aa-906a4d32a3c4): kiến trúc và các công cụ, kiểu ứng dụng phân tích của SAP S/4HANA Cloud Public Edition.

Các nguồn SAP cần được mở ở edition/release phù hợp khi triển khai. Sơ đồ lựa chọn, số liệu, ngưỡng thời gian và tài khoản trong bài là ví dụ học tập, không phải kết quả kiểm thử hay SLA của một hệ thống SAP thật.
