# Chốt ranh giới hệ thống và tiêu chí nghiệm thu từng phương án

> Ranh giới hệ thống phải chỉ ra nơi quyết định ý nghĩa số liệu, nơi giữ dữ liệu, nơi áp dụng quyền và bên chịu trách nhiệm khi kết quả sai hoặc chưa đủ. Một phương án phân tích SAP chỉ được nghiệm thu khi có bằng chứng xuyên suốt các ranh giới đó; kết nối thành công, chạy hết job hay mở được một story chưa chứng minh sản phẩm dữ liệu dùng được.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Vẽ ranh giới trách nhiệm của S/4HANA, lớp trích xuất, Datasphere hoặc BW/4HANA, SAC và đội vận hành cho một đầu ra cụ thể.
- Phân biệt nguồn chuẩn của nghiệp vụ, nguồn chuẩn của bản công bố và nơi trình bày báo cáo.
- Viết hợp đồng cho một luồng dữ liệu gồm ngữ nghĩa, khóa, phạm vi, độ mới, quyền, xử lý lỗi và bằng chứng bàn giao.
- Đặt tiêu chí nghiệm thu khác nhau cho phân tích nhúng, kho tích hợp, sản phẩm dữ liệu và kế hoạch.
- Dùng dữ liệu chi tiết, số tổng theo tổ chức, lượt nạp lại và tài khoản âm tính để phát hiện phương án chỉ đúng ở bề mặt.

Các tình huống và ngưỡng kiểm thử trong bài là dữ liệu học tập giả định. Chúng không phải mã đối tượng chuẩn, khả năng đã được bật hay cam kết hiệu năng của SAP trên một hệ thống thực tế.

## 1. Ranh giới không chỉ là đường nối giữa hai hộp

Một sơ đồ có S/4HANA → Datasphere → SAC mới cho biết tên các thành phần. Để dùng được khi triển khai, cần trả lời ít nhất năm câu hỏi tại mỗi ranh giới.

| Loại ranh giới | Câu hỏi cần chốt | Ví dụ bằng chứng |
|---|---|---|
| Nghiệp vụ và ngữ nghĩa | Ai quyết định doanh thu gồm những chứng từ nào, dấu nào và ngày nào? | Hồ sơ chỉ tiêu được nghiệp vụ xác nhận |
| Dữ liệu và lưu trữ | Dữ liệu chỉ được truy vấn hay được sao chép? Bản nào được giữ làm lịch sử? | Sơ đồ luồng, danh sách đối tượng, chính sách bản chốt |
| Tích hợp | Một lần đọc/nạp có phạm vi gì, thế nào là đầy đủ, thay đổi/xóa được thể hiện ra sao? | Hợp đồng nguồn–đích và log đối chiếu |
| Danh tính và quyền | Người dùng được xem hoặc sửa gì ở từng lớp? Tài khoản kỹ thuật có phạm vi nào? | Ma trận quyền và ca thử được phép/bị từ chối |
| Vận hành | Ai phát hiện, ai xử lý, ai cho công bố lại? | Quy trình sự cố, chủ sở hữu và bằng chứng chạy thử |

Đặt một thành phần “ngoài phạm vi” không có nghĩa là bỏ qua phụ thuộc của nó. Nếu đội dự án không được sửa nguồn S/4HANA, vẫn phải ghi ai cung cấp dữ liệu, cam kết giao diện và cách xử lý khi giao diện không đáp ứng. Một phụ thuộc không có người nhận trách nhiệm là khoảng trống, không phải đã được loại khỏi phạm vi.

### 1.1. Ba loại nguồn chuẩn có thể khác nhau

1. **Nguồn chuẩn giao dịch:** hệ thống ghi nhận chứng từ và trạng thái nghiệp vụ có thẩm quyền. Trong tình huống bán hàng, đây có thể là đối tượng nguồn đã được đội nghiệp vụ chọn trong S/4HANA.
2. **Nguồn chuẩn của bản báo cáo công bố:** tập dữ liệu đã chốt cùng bộ lọc, phiên bản quy tắc, mốc dữ liệu và sự chấp nhận. Nó có thể nằm ở kho dữ liệu và không tự thay đổi mỗi khi nguồn có bổ sung muộn.
3. **Nguồn chuẩn của kế hoạch:** mô hình và phiên bản được phép nhập, duyệt hoặc khóa kế hoạch. Nó không đồng nghĩa với actuals đọc từ nguồn.

SAC có thể trình bày nhiều loại số liệu nhưng giao diện không tự trở thành nguồn chuẩn cho mọi số đó. Ngược lại, một hóa đơn đúng tại nguồn không đủ chứng minh báo cáo đa công ty đã tổng hợp đúng.

### 1.2. Ranh giới đọc và ghi phải vẽ riêng

Mũi tên đọc actuals và mũi tên ghi kế hoạch có hậu quả khác nhau. Cần nêu nơi lưu giá trị nhập, ai được sửa, phiên bản nào được sửa và liệu có ghi trở lại hệ thống nghiệp vụ hay không.

Không có yêu cầu và thiết kế được duyệt thì không vẽ mũi tên “SAC ghi về S/4HANA”. Việc nhập kế hoạch vào một mô hình SAC không tự cập nhật chứng từ bán hàng hay kế hoạch ở mọi hệ thống nguồn.

## 2. Mỗi phương án có một ranh giới nghiệm thu khác nhau

Các phương án dưới đây là những lát cắt của kiến trúc, không phải năm sản phẩm loại trừ lẫn nhau. Ví dụ, một sản phẩm dữ liệu được cung cấp qua SAP Business Data Cloud có thể được xử lý trong Datasphere rồi tiêu thụ ở SAC; một doanh nghiệp có thể giữ BW/4HANA cho lịch sử và thêm một luồng mới ở Datasphere.

| Phương án | Phạm vi nên ghi rõ | Cổng nghiệm thu đặc thù | Không được suy ra |
|---|---|---|---|
| Phân tích nhúng trong S/4HANA | Query/ứng dụng, phạm vi tổ chức, trạng thái nguồn, điều hướng chứng từ | Đúng dữ liệu và quyền nguồn; làm mới thấy thay đổi trong ngưỡng thử; điều hướng đúng khóa | Tự có lịch sử tại mọi mốc quá khứ hoặc tích hợp mọi nguồn ngoài |
| Datasphere với dữ liệu sao chép | Đối tượng nguồn, loại kết nối, cách nạp, lớp đích, biến đổi, mô hình phân tích | Tính đầy đủ, thay đổi/xóa, nạp lại, mô hình và quyền ở đích | Mọi kết nối đều hỗ trợ cùng cơ chế delta |
| BW/4HANA hoặc kết hợp BW–Datasphere | Tài sản BW giữ lại, điểm cấp dữ liệu, ngữ nghĩa và phần mới ở mỗi nền tảng | Bảo toàn chỉ tiêu/lịch sử cần giữ; đối soát ranh giới; quyền từng hệ | Quyền nguồn tự được sao sang mọi mô hình ở hệ khác |
| Sử dụng sản phẩm dữ liệu trong BDC | Sản phẩm và phiên bản xác định, phạm vi nguồn, điều kiện truy cập, bên cung cấp và bên tiêu thụ | Có quyền dùng thực tế; dữ liệu đúng nhu cầu; cập nhật và vòng đời có chủ sở hữu | Thấy trong catalog là đã được cấp phép và truy cập |
| SAC cho báo cáo và kế hoạch | Kết nối đọc, mô hình/phiên bản kế hoạch, quyền nhập, khóa và nơi lưu | Actuals đúng; kế hoạch nhập/lưu đúng nơi; quy trình phiên bản và khóa đạt | Một story live thông thường tự hỗ trợ nhập kế hoạch |

Tài liệu SAP mô tả các nhóm khả năng theo từng loại kết nối Datasphere; vì vậy cần tra đúng loại kết nối thay vì chỉ viết “Datasphere hỗ trợ delta”. Bảng nguồn–đích của replication flow còn phân biệt các kiểu nạp được hỗ trợ. Đây là tiền đề để thiết kế thử nghiệm, không phải bằng chứng thử nghiệm đã đạt trên landscape đang triển khai. Tham khảo mục Tài liệu tham khảo.

Với SAC, phân biệt kết nối live để tiêu thụ mô hình Datasphere với cấu hình tích hợp cho planning. Khả năng đọc actuals, nơi lưu plan và các điều kiện liên kết tenant phải được kiểm tra riêng. Bài này không hướng dẫn bật các khả năng đó trên hệ thống thật.

## 3. Viết hợp đồng cho từng mũi tên dữ liệu

Một hợp đồng ngắn nhưng đủ kiểm chứng tốt hơn danh sách dài tên công nghệ. Mỗi luồng cần có mã, bên cung cấp, bên nhận và bảy nhóm thông tin dưới đây.

| Nhóm | Nội dung tối thiểu cần ghi |
|---|---|
| Đối tượng và ngữ nghĩa | Nguồn chuẩn, loại chứng từ, chỉ tiêu, dấu, đơn vị, tiền tệ, grain và trường thời gian |
| Danh tính bản ghi | Khóa đủ ngữ cảnh; quy tắc phiên bản/cập nhật/xóa; cách nhận diện dòng trùng |
| Phạm vi | Hệ nguồn, công ty, năm/kỳ, trạng thái được lấy, bộ lọc và ngoại lệ |
| Thời gian | Mốc nguồn, mốc hoàn tất đọc/nạp, mốc công bố, ngưỡng độ trễ và cách chứng minh đầy đủ |
| Quyền và sử dụng | Tài khoản kỹ thuật, danh tính người dùng, quyền đọc/ghi, trường nhạy cảm, xuất dữ liệu |
| Lỗi và khôi phục | Khi nào không công bố; phát hiện nạp thiếu; nạp lại có kiểm soát; xử lý bản ghi không hợp lệ |
| Bằng chứng và trách nhiệm | Log, tập kiểm thử, phép đối chiếu, người xử lý chênh lệch và người chấp nhận |

### 3.1. Ví dụ hợp đồng ở mức đủ để triển khai thử

```yaml
interface_id: SALES_ACTUALS_DEMO_V1
purpose: "Cấp doanh thu thuần cho bản công bố quản trị tháng 11"
source_authority: "Đối tượng chứng từ được Finance xác nhận trong hệ S4A"
target_responsibility: "Lưu và kiểm chứng các dòng trong phạm vi trước khi công bố"
grain: "Một dòng chứng từ theo khóa nghiệp vụ đã được xác nhận"
key_context:
  - source_system
  - company_code
  - fiscal_year
  - document_id
  - item_id
measure:
  name: signed_net_sales
  unit: million_VND
  tax: excluded
  sign_rule: "Dòng bán tăng số; dòng điều chỉnh giảm giữ dấu âm đã chuẩn hóa"
scope:
  company_codes: ["1000", "2000"]
  posting_period: "2026-11"
  status_rule: "Chỉ dòng đã được ghi nhận theo quy tắc Finance của case"
publication:
  release_id: NOV_CLOSE_V1
  completeness_rule: "Đủ các đối tượng và phạm vi đã định, có đối chiếu từng công ty"
  late_arrival_rule: "Đưa vào đề nghị bản điều chỉnh; không ghi đè bản đã chốt"
security:
  no_scope_user: "Không được đọc chi tiết hoặc số tổng qua các đường đã bàn giao"
acceptance_owner: "Finance owner của chỉ tiêu trong case"
```

Tên trường và mã trong đoạn trên là hợp đồng minh họa, không phải cấu hình có thể dán vào SAP. Khóa có đủ các trường nêu trên hay không phải được xác nhận với đối tượng nguồn thực tế; không áp một khóa chung cho mọi loại chứng từ hoặc sản phẩm dữ liệu.

### 3.2. Nạp lại không đồng nghĩa với cộng lại

Giả sử đích đã có đủ bốn dòng và bên vận hành chạy lại cùng phạm vi vì nghi ngờ lỗi. Hợp đồng cần mô tả một trong các cơ chế thích hợp: thay thế nguyên phạm vi có kiểm soát, hợp nhất theo khóa và phiên bản, hoặc xử lý luồng thay đổi theo ngữ nghĩa nguồn đã xác minh.

Điều cần nghiệm thu là **trạng thái đích đúng và không tăng trùng sau nạp lại**, không phải bắt mọi nguồn dùng chung một câu lệnh. Một bản ghi nguồn thay đổi, một tín hiệu xóa và một dòng đảo nghiệp vụ không được coi là cùng một loại sự kiện.

Cũng không lấy `MAX(thời_gian_dữ_liệu)` làm bằng chứng duy nhất cho tính đầy đủ. Một dòng rất mới có thể đã đến trong khi một phần công ty khác vẫn thiếu. Phải kiểm tra cả phạm vi và trạng thái hoàn tất tương ứng của luồng.

## 4. Đặt tiêu chí theo ba tầng bằng chứng

### 4.1. Tầng 1: kỹ thuật truy cập được

Ví dụ: xác thực thành công, nhìn thấy đối tượng, job kết thúc, query trả kết quả, người dùng mở được story. Đây là điều kiện cần, nhưng chỉ trả lời hệ thống có thể trao đổi hoặc hiển thị hay không.

### 4.2. Tầng 2: dữ liệu và hành vi đúng

- Cùng phạm vi, cùng thời điểm, cùng quy tắc dấu và tiền tệ thì số chi tiết và số tổng phải khớp kỳ vọng.
- Khóa không bị mất ngữ cảnh, join không nhân dòng, dữ liệu điều chỉnh không bị lọc sai.
- Dòng thiếu, lỗi biến đổi hoặc phạm vi nạp chưa đủ không được ngụy trang thành số 0.
- Người dùng chỉ thấy hoặc sửa phần được phép; ca thử phủ cả truy vấn, điều hướng và xuất dữ liệu trong phạm vi bàn giao.
- Nạp lại, thay đổi đến muộn và nguồn gián đoạn phải cho kết quả đã được định nghĩa.

### 4.3. Tầng 3: sản phẩm được tiếp nhận

Cần có phiên bản đối tượng đã triển khai, người chấp nhận, hướng dẫn sử dụng và bộ bằng chứng để vận hành tiếp tục được. Với chỉ tiêu kế toán hoặc quản trị, người xác nhận ngữ nghĩa và người nhận vận hành có thể là hai bên khác nhau.

Một mục có thể mang trạng thái **chưa thử**, **đạt**, **không đạt** hoặc **không áp dụng có lý do**. Không chuyển “chưa có môi trường để thử” thành “đạt có điều kiện”. Nếu một điều kiện loại của phương án chưa đáp ứng, giữ cổng đó chưa đạt dù các màn hình khác chạy được.

### 4.4. Viết ngưỡng đo được, tránh “nhanh, đúng, an toàn”

| Cách viết mơ hồ | Cách viết có thể kiểm chứng trong một case giả định |
|---|---|
| Số liệu phải đúng | Bốn dòng hợp lệ có tổng 230; công ty 1000 là 150 và 2000 là 80, sai lệch số nguyên triệu VND bằng 0 |
| Dữ liệu gần realtime | Với sự kiện đã commit được theo dõi, đo từ commit nguồn đến lần làm mới thấy thay đổi; ít nhất 19/20 ca thử không quá 120 giây |
| Báo cáo phải nhanh | Với bộ dữ liệu và kịch bản đã cố định, ít nhất 19/20 truy vấn đại diện hoàn tất không quá 5 giây ở mức 10 người dùng thử đồng thời |
| Có bảo mật | U-1000 chỉ thấy công ty 1000; U-NONE không lấy được chi tiết hoặc tổng qua query, story và export trong scope |
| Tự khôi phục được | Khi một phần nạp lỗi, không công bố mới; sau xử lý và nạp lại cùng phạm vi vẫn chỉ có bốn khóa dự kiến, số tổng đúng |

Các ngưỡng 120 giây, 5 giây và tải 10 người dùng là yêu cầu minh họa, không phải số chuẩn của một sản phẩm. Báo cáo thử phải ghi môi trường, cỡ dữ liệu, thời điểm, tải, loại truy vấn và cách đo. Hai phép đo độ mới và thời gian trả truy vấn là hai phép thử khác nhau; một query nhanh không chứng minh dữ liệu vừa được cập nhật.

## 5. Sơ đồ nghiệm thu xuyên ranh giới

```mermaid
flowchart LR
    A["Nguồn chứng từ S4 đã xác nhận"] --> B["Giao diện và phạm vi dữ liệu"]
    B --> C["Nạp hoặc truy vấn theo phương án"]
    C --> D["Kiểm khóa, dấu và tính đầy đủ"]
    D --> E{"Dữ liệu đủ và đối chiếu đạt?"}
    E -->|"Không"| F["Chặn công bố, xử lý và nạp lại có kiểm soát"]
    F --> C
    E -->|"Có"| G["Mô hình và chỉ tiêu đã chốt"]
    G --> H["Kiểm quyền từng tài khoản"]
    H --> I["Báo cáo hoặc phiên bản kế hoạch"]
    I --> J["Nghiệp vụ xác nhận, vận hành nhận bàn giao"]
```

Sơ đồ thể hiện logic kiểm chứng, không mô tả mọi công nghệ có cùng cơ chế lưu trữ. Với phân tích nhúng, không nhất thiết có bước sao chép vào kho; đối tượng truy vấn và kết quả tại mốc thử vẫn phải được đối chiếu. Với dữ liệu sao chép, tính đầy đủ và trạng thái đích là trách nhiệm bắt buộc ở ranh giới nạp.

Kiểm quyền đặt sau mô hình trên sơ đồ để thể hiện có một cổng kiểm thử rõ ràng, không phải cho phép chờ cuối dự án mới thiết kế quyền. Yêu cầu quyền và bảo vệ dữ liệu phải có từ hợp đồng đầu vào.

## 6. Ví dụ hoàn chỉnh: chốt doanh thu và kế hoạch theo hai công ty

### 6.1. Đầu vào và yêu cầu

Doanh nghiệp giả định có S/4HANA cho hai công ty, một kho BW/4HANA đang giữ lịch sử và nhu cầu thêm một báo cáo SAC. Finance yêu cầu:

- Người quản lý xem actuals tháng 11 theo công ty và đối chiếu xuống các dòng được phép.
- Bản công bố tháng phải tái hiện được dù nguồn bổ sung dữ liệu muộn.
- Nhập forecast tháng 12 theo công ty trong một phiên bản được phân quyền; không thay đổi actuals.
- Đội vận hành phát hiện nạp thiếu và chạy lại mà không tạo dòng trùng.

Trong case, Finance đã xác nhận nguồn chuẩn và quy tắc doanh thu thuần sau điều chỉnh, chưa gồm thuế. Đơn vị mọi số tiền dưới đây là **triệu VND**; không có bước quy đổi tiền tệ. Tập nguồn trong phạm vi bản chốt `NOV_CLOSE_V1` gồm:

| Khóa minh họa | Công ty | Loại dòng trong case | Số tiền có dấu |
|---|---|---|---:|
| S4A/1000/2026/D101/10 | 1000 | Bán hàng đã ghi nhận | +180 |
| S4A/1000/2026/C101/10 | 1000 | Điều chỉnh giảm hợp lệ | −30 |
| S4A/2000/2026/D201/10 | 2000 | Bán hàng đã ghi nhận | +90 |
| S4A/2000/2026/C201/10 | 2000 | Điều chỉnh giảm hợp lệ | −10 |

Bộ kế hoạch so sánh tháng 11 đã được duyệt, ở cấp **công ty–tháng**, gồm 1000 = 160 và 2000 = 100. Không nhân dòng kế hoạch theo số dòng chứng từ. Đây là plan của tháng 11 để so sánh, tách khỏi forecast tháng 12 sẽ nhập sau đó.

### 6.2. Kết quả bắt buộc

| Phạm vi | Actual | Plan tháng 11 | Actual − Plan |
|---|---:|---:|---:|
| Công ty 1000 | 180 − 30 = 150 | 160 | −10 |
| Công ty 2000 | 90 − 10 = 80 | 100 | −20 |
| Tổng được phép của hai công ty | 230 | 260 | −30 |

Nếu tỷ lệ chênh lệch được định nghĩa là `(Actual − Plan) / Plan × 100`, tỷ lệ tổng là `−30 / 260 × 100 ≈ −11,5385%`, làm tròn hai chữ số thành `−11,54%`. Không cộng hoặc lấy trung bình đơn giản tỷ lệ của hai công ty để thay cho tỷ lệ tổng. Quy tắc xử lý mẫu số 0 phải có ở hồ sơ chỉ tiêu nếu phạm vi có trường hợp đó.

Một kết quả sai 1000 = 170 và 2000 = 60 vẫn có tổng 230. Vì vậy, đạt số tổng toàn doanh nghiệp **không đủ**: phải khớp từng công ty, khóa và dấu dòng.

### 6.3. Ba điểm quyết định kiến trúc

**Điểm 1: tách nhu cầu hiện hành khỏi bản chốt.** Phân tích nhúng có thể phục vụ người vận hành cần xem trạng thái nguồn hiện tại trong phạm vi phù hợp. Nhưng bản `NOV_CLOSE_V1` cần tập dữ liệu và metadata tái hiện được; một query chỉ đọc trạng thái hiện hành không tự thay thế yêu cầu lưu bản chốt. Vì BW đang giữ lịch sử đáng tin trong case, nhóm giữ phạm vi đó ở BW thay vì nhân đôi toàn bộ lịch sử chỉ để dựng story mới.

**Điểm 2: xác định một nơi tính chỉ tiêu cho mỗi đường bàn giao.** Đội BW giữ định nghĩa actuals đã chốt và cung cấp kết quả theo giao diện đã thống nhất. Nếu có lớp Datasphere bổ sung, phải quyết định nó chỉ bổ sung chiều/phạm vi nào hoặc có tính lại chỉ tiêu nào; không để BW và Datasphere âm thầm dùng hai công thức đều tên “doanh thu”. Quyền dữ liệu ở các lớp tiêu thụ được ánh xạ và kiểm thử, không coi nhãn role giống nhau là đủ.

**Điểm 3: tách actuals khỏi thao tác planning.** SAC là nơi trình bày và, nếu cấu hình/giấy phép của case đáp ứng, cung cấp mô hình forecast được phép nhập. Đường đọc actuals không mặc nhiên là đường ghi kế hoạch. Nhóm chưa có bằng chứng về một chức năng thì ghi là phụ thuộc cần kiểm chứng, không gộp vào nghiệm thu báo cáo rồi coi planning đã đạt.

Một nhánh BDC chỉ được đưa vào phương án chính thức sau khi có sản phẩm dữ liệu cụ thể đáp ứng chỉ tiêu, grain, phạm vi, quyền truy cập và các điều kiện sử dụng. Trong case chưa xác minh được sản phẩm như vậy, nên nhánh này là lựa chọn đang đánh giá, không phải một nguồn đã bàn giao.

### 6.4. Phiếu ranh giới và nghiệm thu mẫu

| Mục | Quyết định của case |
|---|---|
| Mã sản phẩm | SALES_CLOSE_AND_FORECAST_DEMO_V1 |
| Phạm vi actuals | Hai công ty 1000/2000, kỳ 2026-11, bốn dòng đã xác nhận |
| Bên chuẩn ngữ nghĩa | Finance owner xác nhận nguồn, dấu, kỳ và cách so sánh plan |
| Bản chốt và lịch sử | Đội BW giữ tập chốt và metadata phiên bản; không tự ghi đè bản công bố |
| Lớp tích hợp bổ sung | Chỉ thêm Datasphere nếu có nhu cầu và đối tượng cụ thể; mọi biến đổi bổ sung phải đối chiếu |
| Bên tiêu thụ | Đội SAC nhận mô hình/giao diện được duyệt, dựng story và đường truy vết phù hợp |
| Đường planning | Mô hình forecast tháng 12 và nơi lưu được ghi riêng; không ghi vào actuals |
| Ngoài phạm vi ghi | Không tạo/sửa chứng từ nguồn; không tự ghi plan trở lại S/4HANA |
| Tiêu chí actuals | Bốn khóa duy nhất; 150/80/230; không nhân plan 160/100/260 |
| Tiêu chí vận hành | Nạp thiếu chặn công bố; nạp lại không tăng trùng; có log và người xử lý |
| Chấp nhận cuối | Finance chấp nhận số/ngữ nghĩa; chủ hệ và vận hành nhận phần kỹ thuật trong trách nhiệm |

Phiếu này là đầu ra hoàn chỉnh ở mức quyết định, không thay cho tài liệu triển khai của các đối tượng cụ thể. Khi chuyển sang thiết kế chi tiết, bổ sung tên query/model, phiên bản, thông số kết nối và cách kiểm chứng chính xác đã được xác minh.

### 6.5. Ma trận ca thử đi qua từng ranh giới

| ID | Dữ kiện/thao tác thử | Kết quả kỳ vọng | Bằng chứng |
|---|---|---|---|
| AC-01 | Đọc tập nguồn và đối chiếu đích cùng phạm vi bản chốt | Đủ bốn khóa, không rơi dòng âm | Danh sách khóa và chênh lệch từng dòng |
| AC-02 | Tổng hợp actuals theo công ty và toàn phạm vi | 150, 80 và 230 | Kết quả tính độc lập và query/model đích |
| AC-03 | Kết hợp plan công ty–tháng với actuals | Plan tổng 260, không thành 520 do join hai dòng actual ở mỗi công ty | Kiểm tra grain trước/sau join |
| AC-04 | Chạy lại cùng phạm vi với cùng dữ liệu nguồn | Vẫn bốn khóa, tổng 230; không thành tám dòng | Log lượt chạy và đối chiếu trước/sau |
| AC-05 | Lỗi nạp ở công ty 2000, công ty 1000 đã tới | Không công bố bản mới như thể đủ hai công ty | Trạng thái đầy đủ và cờ chặn công bố |
| AC-06 | U-1000, U-2000, U-ALL, U-NONE truy cập các đường trong scope | Kết quả theo bảng quyền bên dưới | Log/query/export của từng tài khoản |
| AC-07 | Nhập forecast tháng 12: 1000 = 170, 2000 = 110 | Phiên bản nháp lưu tổng 280, đọc lại đúng; actuals tháng 11 không đổi | Dữ liệu trước/sau và thông tin phiên bản |
| AC-08 | Tài khoản chỉ xem cố sửa; tài khoản nhập sửa phiên bản đã khóa | Bị ngăn theo thiết kế đã duyệt, không thay số | Log thử và readback mô hình |

Ma trận quyền của case:

| Tài khoản | Actuals `NOV_CLOSE_V1` | Quyền planning giả định |
|---|---|---|
| U-1000 | Hai dòng công ty 1000, tổng 150 | Chỉ nhập forecast nháp công ty 1000 nếu được cấp riêng |
| U-2000 | Hai dòng công ty 2000, tổng 80 | Chỉ nhập forecast nháp công ty 2000 nếu được cấp riêng |
| U-ALL | Bốn dòng, tổng 230 | Quyền nhập/duyệt không tự có; phải cấp theo vai trò riêng |
| U-NONE | Không lấy được chi tiết hoặc số tổng của hai công ty | Không nhập, không xem plan ngoài quyền |

Không hiển thị 0 cho U-NONE như thể doanh nghiệp không có doanh thu. Hành vi từ chối hoặc không cung cấp dữ liệu phải được xác định để không lộ số tổng qua KPI, bộ lọc, export hoặc liên kết trong phạm vi được bàn giao.

### 6.6. Ngoại lệ: dòng giảm đến muộn

Sau khi bản chốt đã được chấp nhận, một điều chỉnh giảm 20 của công ty 2000 thuộc kỳ tháng 11 được giao đến lớp phân tích muộn. Khóa mới khác bốn khóa ban đầu và có dấu −20 theo quy tắc case.

- Báo cáo hiện hành đủ dữ liệu mới có actuals 1000 = 150, 2000 = 60, tổng = 210.
- `NOV_CLOSE_V1` vẫn là 150/80/230 nếu chính sách giữ nguyên bản chốt đã được phê duyệt.
- Nếu Finance duyệt bản điều chỉnh `NOV_CLOSE_V2`, bản mới có 150/60/210, giữ bằng chứng dòng mới và lý do thay đổi.
- Plan tháng 11 vẫn là 160/100/260 nếu không có quyết định sửa plan. Chênh lệch của bản V2 là −10/−40/−50; không sửa plan để làm mất chênh lệch.
- Chạy lại phạm vi V2 phải giữ đúng năm khóa và tổng 210, không cộng dòng −20 thêm lần nữa.

Hai tổng 230 và 210 có thể đều hợp lệ khi đi kèm hai phiên bản/phạm vi thời gian khác nhau. Lỗi là trình bày chúng như cùng một bản hoặc âm thầm thay V1 mà không có dấu vết. Nhánh này phải có ca thử và người được quyền quyết định công bố lại.

## 7. Bàn giao trách nhiệm để không đổ lỗi qua từng lớp

| Khi có vấn đề | Bên cần cung cấp bằng chứng trước | Câu hỏi cần trả lời |
|---|---|---|
| Nguồn và đích lệch một công ty | Bên cung cấp giao diện và đội nạp | Có đủ phạm vi, cùng bộ lọc, đúng mốc và xử lý thay đổi không? |
| Đích đúng, mô hình sai tổng | Đội mô hình | Grain/join/dấu/tỷ lệ có bị đổi không? |
| Mô hình đúng, người dùng thấy quá nhiều | Đội phân quyền và đội ứng dụng liên quan | Danh tính và kiểm tra quyền ở điểm nào bị khác hợp đồng? |
| Actual đúng, plan thay số sai | Đội planning và chủ quy trình | Có đúng mô hình, phiên bản, công ty, khóa và quyền thao tác không? |
| Story không truy vấn được khi nguồn gián đoạn | Đội kết nối và vận hành | Sản phẩm có phụ thuộc truy vấn nguồn trực tiếp không, phải báo trạng thái nào? |
| Bản chốt thay đổi không giải thích được | Chủ bản công bố và đội kho | Có giữ metadata, quy tắc điều chỉnh và khả năng tái hiện không? |

Một bên có thể giữ nhiều trách nhiệm, nhưng không để một bước quan trọng “do hệ thống tự xử lý” mà không nêu người nhận. Bằng chứng cần định vị lỗi trước khi thay đổi dữ liệu; không tùy tiện sửa story để che chênh lệch từ luồng nạp.

Khi chuyển sang vận hành, lưu ít nhất: mã phiên bản đối tượng, phạm vi được duyệt, log mẫu, bộ số kỳ vọng, danh sách ca thử và kết quả, điểm liên hệ xử lý, cách nhận biết dữ liệu chưa đủ và điều kiện công bố lại. Mật khẩu và bí mật kết nối không thuộc bộ tài liệu bàn giao học thuật hoặc báo cáo QA.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai/biểu hiện | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Vẽ mọi mũi tên hai chiều | Người đọc tưởng có thể sửa nguồn qua báo cáo hoặc plan tự ghi về ERP | Tách đọc/ghi, chỉ rõ thao tác, nơi lưu và phạm vi được phép |
| Chỉ đối chiếu tổng 230 | Phân bổ 170/60 bị bỏ lọt dù công ty đúng phải là 150/80 | Đối chiếu khóa, công ty và số có dấu trước khi nhận tổng |
| Gọi job thành công là dữ liệu đầy đủ | Một đối tượng hoặc công ty thiếu vẫn được công bố | Định nghĩa cổng đầy đủ theo scope, chặn công bố khi chưa đạt |
| Coi nạp lại là append toàn bộ | Bốn dòng thành tám, số tăng gấp đôi | Chọn và thử cơ chế thay thế/hợp nhất/xử lý thay đổi phù hợp nguồn |
| Gán quyền story thay cho quyền dữ liệu | Người dùng gọi query/export có thể thấy ngoài scope | Kiểm từng đường truy cập đã bàn giao bằng tài khoản âm tính |
| Dùng actuals live để hứa nhập plan | Đọc được nhưng không có mô hình, nơi lưu hoặc quyền planning thích hợp | Tách ca thử báo cáo khỏi nhập/lưu/khóa phiên bản kế hoạch |
| Ghi “BDC có dữ liệu” khi mới thấy tên trong catalog | Phương án thiếu quyền dùng hoặc sai grain/phạm vi | Kiểm sản phẩm cụ thể, điều kiện truy cập và dữ liệu mẫu trước khi chốt |
| Ghi đè V1 bằng dòng đến muộn | Không tái hiện được con số đã được ký nhận | Giữ bản công bố, có luồng duyệt V2 và đối chiếu thay đổi |

## 9. Bài thực hành

### Bài 1 — Phát hiện hợp đồng còn thiếu

Một phiếu ghi: “S/4HANA → Datasphere → SAC, nạp mỗi 15 phút, tổng tháng phải giống Finance”. Người dùng chỉ được xem công ty 1000. Báo cáo phải có số như đã công bố cuối tháng, nhưng nguồn có thể nhận điều chỉnh muộn.

Hãy bổ sung ít nhất sáu mục cụ thể còn thiếu, trong đó phải có khóa/grain, bản chốt và quyền. Đầu ra là một bảng mục cần chốt, người xác nhận và bằng chứng cần có; không cần bịa tên đối tượng SAP.

### Bài 2 — Đừng nhận một tổng đúng

Nguồn trong phạm vi đã chốt có công ty 1000: +180 và −30; công ty 2000: +90 và −10, đơn vị triệu VND. Đích có đủ bốn dòng nhưng đã gán nhầm 20 doanh thu từ công ty 2000 sang 1000; tổng hiển thị vẫn là 230.

Tính số đúng/sai theo công ty. Viết hai tiêu chí nghiệm thu phát hiện lỗi này và giải thích vì sao tiêu chí tổng đơn lẻ không đủ. Đầu ra phải gồm phép tính và mức kiểm tra cần thực hiện.

### Bài 3 — Lỗi giữa lượt nạp và nạp lại

Nguồn của một bản công bố có bốn khóa hợp lệ: K1 thuộc công ty 1000 mang +180, K2 thuộc công ty 1000 mang −30, K3 thuộc công ty 2000 mang +90 và K4 thuộc công ty 2000 mang −10; đơn vị triệu VND. Mỗi khóa nhận diện đúng một dòng trong phạm vi này. Lần nạp đầu chỉ có K1/K2; lượt công ty 2000 lỗi. Sau sửa lỗi, vận hành muốn chạy lại toàn phạm vi. Cơ chế đích chưa được xác nhận là append hay hợp nhất.

Nêu trạng thái công bố trước khi khôi phục, dữ kiện kỹ thuật cần làm rõ trước khi chạy lại và ba kiểm tra bắt buộc sau nạp lại. Đầu ra phải tránh hứa rằng hệ thống sẽ tự chống trùng khi chưa có bằng chứng.

### Bài 4 — Chốt phần planning mà không mở quyền nguồn

Người dùng có quyền xem actuals hai công ty, được nhập forecast nháp tháng 12 chỉ cho công ty 1000, không được sửa actuals hoặc phiên bản đã khóa. Actuals tháng 11 là 150/80; forecast nháp tháng 12 ban đầu là 165/110. Người dùng đổi công ty 1000 từ 165 lên 170.

Vẽ hoặc mô tả hai đường đọc/ghi, tính forecast tổng sau thao tác và viết bốn ca thử, gồm ít nhất hai ca âm tính. Chỉ rõ điều chưa thể kết luận từ việc story live đọc actuals thành công.

## 10. Câu hỏi tự kiểm tra

1. Vì sao nguồn chuẩn giao dịch và nguồn chuẩn của bản công bố có thể không ở cùng nơi?
2. Một query trả trong một giây có chứng minh độ mới 120 giây không? Vì sao?
3. Khi nào có thể ghi một cổng nghiệm thu là “không áp dụng”, khác gì “chưa thử”?
4. Vì sao catalog hiển thị một sản phẩm dữ liệu chưa đủ để chốt nhánh BDC?
5. Sau khi có điều chỉnh muộn −20 của công ty 2000, bản hiện hành là 210 nhưng V1 vẫn 230. Điều gì phải được giữ để hai con số không gây hiểu nhầm?

## 11. Gợi ý tự đối chiếu

<details>
<summary>Đáp án gợi ý cho Bài thực hành</summary>

**Bài 1.** Một bảng trả lời đủ ba cột được yêu cầu có thể như sau. Các vai trò dưới đây là người cần xác nhận trong tình huống học tập, không khẳng định một dự án thật đã ký nhận.

| Mục cần chốt | Người xác nhận | Bằng chứng cần có |
|---|---|---|
| Nguồn có thẩm quyền và định nghĩa chỉ tiêu, gồm dấu, thuế, tiền tệ, trạng thái và kỳ | Finance owner cùng chủ nguồn | Hồ sơ chỉ tiêu và tập chứng từ mẫu cho ra số kỳ vọng bằng phép tính độc lập |
| Một dòng biểu diễn gì và khóa đủ ngữ cảnh nào nhận diện dòng đó | Chủ dữ liệu nguồn và đội mô hình | Ánh xạ trường và đối chiếu khóa/grain giữa nguồn với đích; kiểm join không nhân dòng |
| Đối tượng nguồn, kiểu kết nối, chế độ nạp và ngưỡng độ mới | Đội tích hợp cùng vận hành | Đối tượng/phiên bản được xác minh, khả năng nguồn–đích và log đo từ thay đổi nguồn đến kết quả được làm mới; không chỉ lịch chạy 15 phút |
| Bản chốt tái hiện số đã công bố và cách nhận điều chỉnh muộn | Chủ bản công bố và Finance owner | Định danh V1, cutoff, tập dữ liệu/quy tắc đã chốt; ca thử thêm dòng muộn không âm thầm đổi V1, có luồng duyệt V2 |
| Quyền chỉ xem công ty 1000 trên từng đường đọc thuộc scope | Đội phân quyền cùng chủ báo cáo | Tài khoản được phép thấy đúng công ty 1000; thử query, story, export và điều hướng ngoài phạm vi bị ngăn theo thiết kế |
| Tính đầy đủ và trạng thái công bố khi một phần nạp lỗi | Đội nạp, vận hành và người duyệt công bố | Ca thử bỏ thiếu một phạm vi làm cổng công bố chưa đạt; giao diện không diễn giải dữ liệu thiếu thành số 0 |
| Cách nạp lại và nơi tiếp nhận lỗi sau bàn giao | Đội tích hợp và chủ vận hành | Cơ chế ghi đích đã xác minh; log chạy lại giữ đúng tập khóa/số tiền và quy trình có người xử lý chênh lệch |

Các mục này cần thiết vì lần lượt kiểm soát ý nghĩa, danh tính, thời gian, lịch sử, quyền và khả năng phục hồi. “15 phút” chỉ mô tả lịch chạy, chưa phải ngưỡng đo độ mới; tên người nhận trách nhiệm cũng chưa thay thế được bằng chứng thử nghiệm.

**Bài 2.** Đúng: 1000 = 180 − 30 = 150; 2000 = 90 − 10 = 80. Đích sai do chuyển 20: 1000 = 170; 2000 = 60; tổng 230 không đổi. Tiêu chí thứ nhất so số theo công ty phải bằng 150/80. Tiêu chí thứ hai đối chiếu từng khóa và công ty gắn với khóa cùng dấu/số tiền theo nguồn để tìm dòng phân bổ sai. Tổng chỉ kiểm tra phép cộng, không bảo toàn ý nghĩa tổ chức của từng dòng.

**Bài 3.** Trước khôi phục, bản mới chưa đủ hai công ty nên không được công bố như đã hoàn chỉnh; nếu tiếp tục cho xem bản trước thì phải gắn đúng phiên bản và trạng thái. Cần xác minh cách ghi đích, khóa, phạm vi thay thế/hợp nhất, ngữ nghĩa thay đổi/xóa và khả năng khôi phục. Sau nạp lại: đủ đúng bốn khóa không trùng; actuals 150/80/230 đúng phạm vi; cổng đầy đủ và log công bố chỉ đạt sau đối chiếu. Có thể thử thêm nạp lại lần nữa để chứng minh kết quả ổn định, nhưng không tự đổi sang cơ chế nạp khác khi chưa được thiết kế.

**Bài 4.** Đường đọc actuals đi qua mô hình/giao diện được duyệt và quyền xem; đường ghi đi vào đúng mô hình forecast nháp, công ty 1000, tháng 12, không vào actuals hoặc hệ giao dịch nguồn. Sau lưu, forecast là 170 + 110 = 280. Bốn ca thử: sửa 1000 hợp lệ và đọc lại 170; sửa 2000 bị từ chối và vẫn 110; sửa phiên bản đã khóa bị ngăn; actuals tháng 11 vẫn 150/80 sau thao tác. Có thể bổ sung tài khoản chỉ xem cố nhập. Story đọc actuals thành công chưa chứng minh cấu hình, nơi lưu, giấy phép hoặc quyền planning đã đáp ứng.

</details>

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra</summary>

**Câu 1.** Hệ giao dịch phản ánh nghiệp vụ được ghi nhận và có thể tiếp tục thay đổi; bản công bố cần tái hiện một phạm vi, cutoff và quy tắc đã được chấp nhận. Do đó bản chốt có thể nằm ở kho, nhưng phải giữ truy vết đến nguồn và không tự nhận là một nguồn giao dịch mới.

**Câu 2.** Không. Một giây đo thời gian trả truy vấn, còn độ mới phải so mốc thay đổi nguồn với mốc người dùng thấy thay đổi trong một lần làm mới. Query có thể trả rất nhanh từ dữ liệu đã cũ hoặc phạm vi chưa nạp đủ.

**Câu 3.** Chỉ khi yêu cầu hoặc tính chất phương án làm tiêu chí đó thật sự không thuộc phạm vi, có lý do và được người chịu trách nhiệm chấp nhận. Ví dụ không có sao chép thì không thử replay vào bảng đích không tồn tại; vẫn phải thử độ đúng/phạm vi truy vấn. Chưa có môi trường thử một chức năng đã cam kết là “chưa thử”, không phải “không áp dụng”.

**Câu 4.** Tên/catalog mới chứng minh khả năng tìm thấy. Cần xác minh sản phẩm và phiên bản đúng, hệ nguồn và formation liên quan, điều kiện sử dụng, quyền truy cập, dữ liệu thực tế, grain và lịch cập nhật. Không thể suy một mục catalog đáp ứng mọi hợp đồng khách hàng.

**Câu 5.** Giữ định danh V1/V2 hoặc hiện hành, phạm vi và mốc dữ liệu, năm khóa của tập mới, lý do dòng muộn, quyết định điều chỉnh và người chấp nhận. Giao diện phải hiển thị phiên bản phù hợp để người đọc không so hai số như cùng một tập dữ liệu.

</details>

## 12. Checklist nghiệm thu phương án

- [ ] Mỗi đầu ra có người dùng, mục đích và chủ sở hữu chấp nhận cụ thể.
- [ ] Sơ đồ chỉ rõ nơi đọc, nơi lưu, nơi tính chỉ tiêu và nơi được phép ghi.
- [ ] Nguồn chuẩn giao dịch, bản công bố và kế hoạch đã được phân biệt.
- [ ] Giao diện có nguồn/đích, grain/khóa, phạm vi, thời gian và ngữ nghĩa thay đổi.
- [ ] Chức năng đã đối chiếu đúng phiên bản, edition, kiểu kết nối và điều kiện sử dụng.
- [ ] Số kỳ vọng được tính theo chi tiết, từng công ty và tổng, không chỉ một KPI.
- [ ] Tiêu chí độ mới tách khỏi thời gian phản hồi và có cách đo rõ ràng.
- [ ] Nạp thiếu, nạp lại và dữ liệu đến muộn có kết quả mong đợi cùng trách nhiệm xử lý.
- [ ] Ca thử quyền phủ đường đọc/ghi và đường export/điều hướng trong scope, kể cả người không có quyền.
- [ ] Planning có mô hình, phiên bản, nơi lưu và quyền riêng; không sửa actuals ngoài thiết kế.
- [ ] Bộ bằng chứng phân biệt đã đạt, không đạt, chưa thử và không áp dụng có lý do.
- [ ] Vận hành nhận được log, hướng xử lý lỗi và điều kiện công bố lại mà không lộ bí mật kết nối.

## Tổng kết

Ghi nhớ: **chốt phương án là chốt điều được phép tin, được phép làm và cách chứng minh ở từng ranh giới**, không phải chỉ chọn chuỗi tên sản phẩm SAP.

## 13. Tài liệu tham khảo

1. [SAP Learning — Describing SAP S/4HANA Embedded Analytics](https://learning.sap.com/courses/analytics-with-sap-solutions/describing-sap-s-4hana-embedded-analytics_a41e48ea-c96c-4149-80d1-2aac9f092d1f): tra vai trò phân tích vận hành, CDS và dữ liệu giao dịch trong S/4HANA; không dùng bài giới thiệu này thay cho xác minh ứng dụng/phiên bản cụ thể.
2. [SAP Help — Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html): kiểm nhóm khả năng của từng loại kết nối Datasphere trước khi chốt mũi tên truy vấn hoặc sao chép.
3. [SAP Help — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): tra ma trận nguồn, đích và kiểu nạp; dùng để xác định điều kiện thử initial/delta chứ không hứa hỗ trợ đồng loạt.
4. [SAP Help — Live Data Connections to SAP Datasphere](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/ad4281e2875949f0b4d45d1072ff4c38.html): kiểm điều kiện và giới hạn của đường SAC tiêu thụ dữ liệu Datasphere qua kết nối live.
5. [SAP Help — Integrate with SAP Analytics Cloud for Planning](https://help.sap.com/docs/SAP_DATASPHERE/43509d67b8b84e66a30851e832f66911/f589cdea41674badaecfa1bf02571b6f.html): phân biệt việc cấp dữ liệu actuals cho mô hình planning với việc lưu và kết hợp dữ liệu kế hoạch.
6. [SAP Help — Defining Analysis Authorizations, SAP BW/4HANA](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/4a27a9cf81661d10e10000000a42189b.html?version=2.0.4): tham khảo cấu hình analysis authorizations trong phiên bản được dẫn; phải chọn tài liệu phù hợp bản BW thực tế khi thiết kế quyền.
7. [SAP Help — Creating Data Products](https://help.sap.com/docs/sap_datasphere/be5967d099974c69b77f4549425ca4c0/ebe9dc05a40c47d3bf8a932120c10609.html): phân biệt tạo/liệt kê sản phẩm dữ liệu với bước yêu cầu quyền sử dụng trong ngữ cảnh BDC; không đồng nhất catalog với quyền dùng đã có.
