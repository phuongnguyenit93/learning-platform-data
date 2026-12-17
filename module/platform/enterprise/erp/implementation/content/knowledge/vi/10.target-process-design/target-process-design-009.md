# Chốt thiết kế cùng process owner trước khi cấu hình diện rộng

## 1. Vì sao cần cổng chốt thiết kế trước khi triển khai cấu hình ERP?

Trong dự án **ERP_IMPLEMENTATION**, sau khi khảo sát hiện trạng và xác định chênh lệch giữa nhu cầu nghiệp vụ với giải pháp ERP (*fit–gap*), đội dự án phải thống nhất **quy trình đích (*to-be*)** trước khi triển khai cấu hình trên diện rộng. Nếu chưa có quyết định cuối cùng về điểm phê duyệt, trách nhiệm, dữ liệu chuẩn hay ngoại lệ, một cấu hình có vẻ chạy được ở phân hệ mua hàng có thể làm đứt luồng nhận kho, hạch toán công nợ, phân quyền hoặc tích hợp phía sau.

**Process owner (chủ quy trình)** là người chịu trách nhiệm về kết quả và kiểm soát của một quy trình nghiệp vụ xuyên suốt các bộ phận có liên quan, theo cơ chế quản trị của doanh nghiệp. Người này phải có thẩm quyền phù hợp để **xác nhận quy trình đích đáp ứng mục tiêu vận hành và rủi ro được chấp nhận**. Chữ ký của process owner là bằng chứng doanh nghiệp hiểu và chấp thuận cách vận hành dự kiến; chữ ký không thay thế phê duyệt chuyên môn riêng về kế toán, bảo mật, dữ liệu hoặc ngân sách khi các nội dung đó vượt thẩm quyền của họ.

**Chốt thiết kế (*design sign-off / design baseline*)** nghĩa là:

1. Đã mô tả rõ luồng chính, ngoại lệ, vai trò và các kiểm soát bắt buộc.
2. Đã quyết định cách xử lý các khoảng trống fit–gap trọng yếu, kể cả phần không được phép triển khai trong đợt hiện tại.
3. Đã liên kết thiết kế với yêu cầu dữ liệu, tích hợp, phân quyền, báo cáo và kiểm thử.
4. Đã có phiên bản tài liệu và bằng chứng phê duyệt, cùng danh sách điều kiện còn mở có chủ xử lý.
5. Sau mốc chốt, các thay đổi có tác động phải đi qua **kiểm soát thay đổi** trước khi đưa vào cấu hình chung.

**Chốt không có nghĩa cấm mọi thay đổi mãi mãi.** Đó là đường cơ sở để quản lý tác động đến phạm vi, tiến độ, chi phí và nghiệp vụ. Có thể làm prototype hoặc thử cấu hình giới hạn **trước** khi chốt để hiểu sản phẩm; nhưng triển khai cấu hình diện rộng trên nhiều pháp nhân, kho, vai trò hoặc giao diện chỉ nên bắt đầu khi cổng thiết kế liên quan đã đạt.

### Kết quả học tập

Sau bài học, người học có thể:

- Xây dựng bộ hồ sơ thiết kế to-be đủ để process owner quyết định.
- Tổ chức workshop xác nhận luồng chính, ngoại lệ, phân nhiệm, dữ liệu và tích hợp liên phòng ban.
- Xác định bằng chứng và tiêu chí đạt cổng chốt, phân biệt quyết định đã chốt với giả định hoặc vấn đề chưa giải quyết.
- Lập ma trận truy vết từ yêu cầu nghiệp vụ đến cấu hình, test case UAT và nghiệm thu.
- Áp dụng quy trình thay đổi sau sign-off và bàn giao thiết kế cho cấu hình, di chuyển dữ liệu, kiểm thử và chuyển đổi hệ thống.

## 2. Đầu vào tối thiểu trước buổi chốt với process owner

Không yêu cầu người chủ quy trình ký một sơ đồ chưa qua kiểm chứng. Cần chuẩn bị:

| Đầu vào | Phải trả lời điều gì? | Bằng chứng gợi ý |
|---|---|---|
| **Phạm vi và mục tiêu ERP** | Pháp nhân, kho, địa điểm, nhóm người dùng, quy trình nào triển khai trong đợt này? Điều gì thuộc ngoài phạm vi? | Scope baseline, mục tiêu/KPI và các ranh giới được phê duyệt. |
| **Hiện trạng (*as-is*)** | Ai thao tác, luồng giấy tờ, ngoại lệ, điểm nhập liệu trùng và rủi ro hiện có là gì? | Sơ đồ quy trình, phỏng vấn, quan sát và mẫu chứng từ. |
| **Yêu cầu nghiệp vụ có thứ tự ưu tiên** | Điều kiện bắt buộc, mong muốn và quy tắc tuân thủ/kiểm soát? | Danh sách yêu cầu có ID, chủ sở hữu và mức ưu tiên. |
| **Kết quả fit–gap và thử giải pháp** | ERP đáp ứng bằng tính năng chuẩn, cấu hình, add-on, phát triển hay quy trình điều chỉnh? | Ma trận fit–gap, kết quả demo/PoC và các vấn đề chưa xác minh. |
| **Năng lực dữ liệu nguồn** | Có thể lấy dữ liệu đúng, đủ, có khóa và chất lượng chấp nhận được? | Danh mục dữ liệu, profiling, thử trích xuất và lỗi dữ liệu. |
| **Kiến trúc hệ thống đích** | Hệ thống nào bị thay, giữ độc lập, giữ và tích hợp? Nguồn chuẩn của từng đối tượng? | System disposition register, sơ đồ tích hợp, nguồn sở hữu dữ liệu. |
| **Nguyên tắc kiểm soát và phân quyền** | Ai tạo, duyệt, ghi sổ, điều chỉnh và xem dữ liệu? Ai không được kiêm nhiệm? | Chính sách phê duyệt, SoD và ma trận vai trò dự kiến. |
| **Giới hạn triển khai** | Hạn go-live, khả năng hỗ trợ, ngân sách, độ trễ tích hợp, khả năng rollback? | Kế hoạch nguồn lực, rủi ro và các quyết định kiến trúc. |

**Nguồn sự thật của từng quyết định** cần rõ ràng. Nếu chủ mua hàng muốn thay quy tắc đối chiếu hóa đơn nhưng kế toán chưa chấp thuận tác động hạch toán, đó vẫn là một **vấn đề cần chốt**, không được đánh dấu toàn quy trình đã phê duyệt.

## 3. Một hồ sơ thiết kế quy trình đích phải chứa những gì?

Sơ đồ BPMN, lưu đồ hoặc slide mô tả dòng công việc là phần mở đầu. Để đội cấu hình có thể xây đúng và đội kiểm thử có thể chứng minh đạt yêu cầu, hồ sơ cần đủ:

| Thành phần | Nội dung phải xác định | Câu hỏi kiểm chứng |
|---|---|---|
| **Mục đích và ranh giới** | Điểm bắt đầu, điểm kết thúc, sự kiện kích hoạt, đơn vị và hệ thống tham gia. | Luồng bắt đầu khi có yêu cầu mua hay khi PO đã được phê duyệt? Kết thúc lúc nhận đủ hay khi trả tiền? |
| **Luồng chính (*happy path*)** | Thứ tự các bước, người thao tác, đầu vào, đầu ra, tình trạng chứng từ. | Ở bước nào đơn, phiếu kho và công nợ chính thức có hiệu lực? |
| **Ngoại lệ và phục hồi** | Thiếu hàng, hủy, từ chối duyệt, sai giá, nhập trùng, thất bại tích hợp, dữ liệu đến muộn. | Lỗi được giữ ở hàng chờ nào? Ai sửa và ai duyệt lại? |
| **Vai trò và trách nhiệm** | Người đề nghị, xét duyệt, ghi nhận, kiểm soát, hỗ trợ, quyền truy vết. | Có ai vừa lập vừa tự phê duyệt giao dịch cần độc lập không? |
| **Quy tắc nghiệp vụ** | Dung sai, điều kiện chuyển trạng thái, tính thuế, đặt giữ tồn, khóa tín dụng, ngày hiệu lực. | Quy tắc có trường hợp ví dụ và kết quả đúng/sai để kiểm thử không? |
| **Dữ liệu và chủ sở hữu** | Mã định danh, nguồn chuẩn, trường bắt buộc, ánh xạ, thời điểm đồng bộ. | Đơn vị nào được sửa hạn mức tín dụng hoặc mã đối tác? |
| **Tích hợp và ranh giới ERP** | Sự kiện gửi/nhận, API/file, độ trễ, retry, chống trùng và giám sát lỗi. | Một thông điệp gửi lại có tạo thêm đơn hoặc phiếu nhập không? |
| **Báo cáo, kiểm soát và đối soát** | Tổng số chứng từ, giá trị, số dư, ngoại lệ, dấu vết và nơi đối chiếu. | Sau một giao dịch, hai đầu nguồn–đích khớp ở mức nào? |
| **Yêu cầu phi chức năng** | Khối lượng, ca làm, tính sẵn sàng, phân quyền, bảo mật, lưu giữ, hiệu năng. | Chuyển ca hay mất kết nối có làm đứt giao dịch không? |
| **Tiêu chí nghiệm thu** | Test case, đầu ra định lượng và vai trò được quyền ký nhận. | Có thể kết luận đạt bằng bằng chứng từ hệ thống thay vì cảm nhận không? |

Tài liệu nên dùng **mã quy trình, bước, yêu cầu, quy tắc và giao diện** nhất quán. Ví dụ: **P2P-01** (quy trình mua–trả), **BR-P2P-03** (quy tắc), **INT-P2P-02** (giao diện), **TC-P2P-06** (test case). Mã là ví dụ nội bộ, có thể theo quy ước riêng của dự án; quan trọng là truy vết được thay đổi.

### 3.1. Thiết kế theo trạng thái và sự kiện, không chỉ tên màn hình

Để tránh “bấm nút chạy được” nhưng nghiệp vụ sai, mô tả mỗi bước với các yếu tố:

1. **Điều kiện vào:** tồn tại chứng từ nguồn, quyền người thao tác, trạng thái và dữ liệu bắt buộc.
2. **Hành động:** tạo, sửa, phê duyệt, xác nhận, ghi sổ, hủy hoặc gửi dữ liệu.
3. **Điều kiện ra:** trạng thái mới, giao dịch được phép tiếp theo và ghi nhận tài chính/kho nếu có.
4. **Kiểm soát:** kiểm tra tự động, người duyệt độc lập, nhật ký hoặc đối soát.
5. **Ngoại lệ:** không đạt điều kiện thì đi đâu, có sửa được không và ai đóng vấn đề?

Ví dụ một phiếu nhận kho ở trạng thái **nháp** chưa mặc nhiên là số tồn đã ghi nhận. Thiết kế phải chỉ rõ **mốc nhận hợp lệ làm tăng tồn** và **mốc lập hóa đơn làm tăng phải trả** theo chính sách được chọn, tránh cùng một lần nhận bị ghi hai lần.

### 3.2. Luồng liên phòng ban và giao điểm trách nhiệm

Sơ đồ minh họa quy trình mua hàng đến công nợ:

~~~mermaid
flowchart TD
    A["Bộ phận yêu cầu: lập đề nghị mua"] --> B{"Người có thẩm quyền phê duyệt?"}
    B -->|Không| X["Trả về sửa hoặc đóng đề nghị"]
    B -->|Có| C["Mua hàng: phát hành PO"]
    C --> D["Kho: tiếp nhận và kiểm đếm"]
    D --> E{"Số lượng / chất lượng đạt?"}
    E -->|Không| F["Ghi ngoại lệ, chờ xử lý"]
    F --> D
    E -->|Có| G["Ghi nhận phiếu nhập hợp lệ"]
    G --> H["Kế toán: đối chiếu PO - nhận - hóa đơn"]
    H --> I{"Đủ điều kiện ghi công nợ?"}
    I -->|Không| J["Chặn hóa đơn, chuyển người kiểm soát"]
    J --> H
    I -->|Có| K["Hạch toán phải trả"]
    K --> L["Thanh toán theo quyền độc lập và đối soát"]
~~~

Đây là **mẫu mô tả**, không phải quy trình bắt buộc cho mọi doanh nghiệp. Một đơn vị có thể sử dụng mua hàng dịch vụ không nhập kho hoặc trả trước; khi đó cần thiết kế nhánh riêng và ký nhận, tránh cố ép vào nhánh ba chứng từ.

## 4. Quy trình chốt thiết kế với process owner

### Bước 1 – Giao một người chịu trách nhiệm chốt từng luồng đầu cuối

Đối với quy trình xuyên mua hàng–kho–kế toán, process owner phải có quyền tổ chức thống nhất giữa các phòng ban. Nếu quyền phê duyệt thay đổi quy trình thuộc một hội đồng, ghi rõ **process owner đề xuất và xác nhận**, **hội đồng/cấp thẩm quyền phê duyệt**. Cần biết người thay thế khi chủ quy trình vắng mặt để không chặn tiến độ bất thường.

### Bước 2 – Gửi tài liệu trước buổi duyệt

Chuyển **bản to-be có mã phiên bản**, tóm tắt thay đổi so với as-is, danh sách fit–gap, ma trận vai trò, yêu cầu dữ liệu, thiết kế tích hợp, báo cáo/kiểm soát và các điểm mở. Đặt các quyết định cần chốt thành câu hỏi cụ thể, ví dụ: **“Hóa đơn vượt số lượng đã nhận có được ghi sổ không, ai được phép phê duyệt ngoại lệ, ngưỡng bao nhiêu?”** Thay vì chỉ hỏi “Sơ đồ này ổn chưa?”.

### Bước 3 – Walkthrough bằng kịch bản có đầu vào và kết quả

Thực hiện cùng chủ quy trình và đại diện các bộ phận liên quan ít nhất một **happy path** và các ngoại lệ trọng yếu. Chọn số lượng, đơn giá, thời điểm, vai trò và trạng thái để kiểm chứng. Nếu ERP có prototype, dùng nó để xác nhận **khả năng thực hiện**, nhưng không suy rằng màn hình minh họa đã bao phủ đầy đủ phân nhiệm, đối soát hoặc hành vi với giao diện bên ngoài.

### Bước 4 – Quyết định từng fit–gap và người chịu trách nhiệm

Với mỗi khoảng trống, thống nhất:

| Phương án | Khi nào cân nhắc | Điều cần quyết định |
|---|---|---|
| **Dùng chức năng chuẩn** | Đáp ứng nghiệp vụ và kiểm soát qua thiết lập tiêu chuẩn. | Phiên bản/edition, giới hạn và bằng chứng thử. |
| **Cấu hình** | ERP cho phép đổi tham số, quyền, workflow, cảnh báo, báo cáo. | Tác động vai trò và phiên bản cấu hình; ai phê duyệt. |
| **Điều chỉnh quy trình** | Doanh nghiệp chấp nhận thực hành chuẩn hơn mà không mất kiểm soát trọng yếu. | Thay đổi trách nhiệm, tài liệu và đào tạo. |
| **Tích hợp hoặc tiện ích** | Một hệ thống chuyên biệt vẫn giữ nhiệm vụ hoặc cần thành phần bổ sung. | Nguồn chuẩn, bản quyền, chi phí, vận hành, bảo mật, lỗi và đối soát. |
| **Phát triển riêng** | Khoảng trống bắt buộc chưa có cách đáp ứng phù hợp. | Chỉ rõ phạm vi, test hồi quy, nâng cấp, thời gian và ngân sách. |
| **Hoãn hoặc loại khỏi phạm vi** | Không bắt buộc tại go-live và rủi ro được chấp thuận. | Ai phê duyệt, tác động nghiệp vụ và cách vận hành tạm thời. |

Không gắn nhãn **“đã chốt”** cho gap chỉ có lời hứa “sẽ tùy biến”. Phải có phương án giải quyết, chủ sở hữu, ngày dự kiến, chi phí/công sức và bằng chứng cần xác minh.

### Bước 5 – Ghi quyết định, xung đột và điều kiện còn mở

Mỗi buổi duyệt phải có biên bản gồm **người tham gia, mã tài liệu/phiên bản, phạm vi, quyết định chốt, điểm không đồng thuận, chủ xử lý, hạn và bước phê duyệt kế tiếp**. Ý kiến trái chiều giữa các phòng ban cần được đưa đến đúng người có thẩm quyền. Không mặc định một bên im lặng là chấp thuận.

### Bước 6 – Phê duyệt theo cổng kiểm tra

Process owner xác nhận bản thiết kế **đủ để cấu hình** trong phạm vi của mình. Các đầu mối tài chính, kho, quản trị dữ liệu, bảo mật, kiến trúc và quản lý dự án phải xác nhận những quyết định ảnh hưởng đến quyền/kiểm soát tương ứng. Sau sign-off, lập bản baseline và thông báo đến đội cấu hình, tích hợp, dữ liệu, UAT và đào tạo.

## 5. Ví dụ thực hành: chốt quy trình mua hàng–kho–công nợ

Giả sử doanh nghiệp phân phối triển khai ERP cho một pháp nhân và một kho. Đơn hàng mua **PO-DEMO-01** đã được duyệt cho **80 chiếc** mã hàng **SP-01**, đơn giá **250.000 VND/chiếc**. Các số liệu hoàn toàn **giả định để học**, chưa thuế, không có chiết khấu hoặc tồn đầu liên quan, và không phải trường hợp từ phụ lục thực hành nào khác.

Doanh nghiệp thống nhất **chỉ ghi công nợ mua khi có số lượng hàng nhận hợp lệ** và áp dụng **dung sai vượt số lượng được nhận bằng 0** trong tình huống mẫu. Đây là **quy tắc đề xuất để duyệt**, không phải tính năng mặc định hoặc quy định áp dụng cho mọi ERP.

### 5.1. Các quyết định nghiệp vụ cần ký nhận

| ID | Vấn đề | Thiết kế đích đề xuất | Người xác nhận |
|---|---|---|---|
| **BR-01** | Phê duyệt PO | Người đề nghị không tự phê duyệt khi PO thuộc diện cần duyệt độc lập. | Chủ mua hàng và kiểm soát nội bộ. |
| **BR-02** | Điều kiện nhập kho | Chỉ tăng tồn khi kho xác nhận số nhận đạt; lưu phiếu nháp không làm tăng tồn ghi nhận. | Trưởng kho và process owner. |
| **BR-03** | Mối liên hệ ba chứng từ | Hóa đơn mua phải đối chiếu với PO và lượng đã nhận chưa được lập hóa đơn. | Kế toán trưởng và chủ mua hàng. |
| **BR-04** | Dung sai số lượng | Hóa đơn vượt lượng đã nhận chưa lập hóa đơn phải bị chặn trong ca ví dụ. | Kế toán trưởng và người có quyền phê duyệt ngoại lệ. |
| **BR-05** | Sai lệch hoặc giao dịch trùng | Chứng từ lỗi giữ trạng thái chờ, có lý do và người xử lý; không tự tạo công nợ hoặc nhập kho lần hai. | Chủ kho, kế toán và tích hợp. |
| **BR-06** | Dữ liệu chuẩn | Mã nhà cung cấp và mã hàng từ nguồn được chỉ định; thay đổi trường nhạy cảm có quy trình xác minh. | Chủ dữ liệu và bảo mật. |
| **BR-07** | Ngày ghi nhận | Ngày hiệu lực phải bám sự kiện nghiệp vụ trong kỳ được phép; sửa ngày phải có quyền và nhật ký. | Kế toán trưởng và quản trị ứng dụng. |

### 5.2. Walkthrough bằng số kiểm soát

| Giai đoạn | Dữ kiện | Kết quả kỳ vọng nếu thiết kế được thực hiện đúng |
|---|---|---|
| Phê duyệt PO | 80 × 250.000 | Giá trị đặt mua **20.000.000 VND**; tồn và phải trả chưa tự tăng. |
| Nhận lần 1 | GR-DEMO-01 nhận đủ **50 chiếc** | Tồn tăng **50**; PO còn mở **30 chiếc**, tương ứng **7.500.000 VND**. |
| Hóa đơn hợp lệ | IV-DEMO-01 cho **50 chiếc** | Giá trị hóa đơn **12.500.000 VND**, được ghi nhận khi đáp ứng quy tắc; không làm tăng tồn lần hai. |
| Hóa đơn sai ở nhánh thử riêng | Bản nháp hóa đơn **52 chiếc** khi chỉ có 50 chiếc đã nhận | **Chặn chênh 2 chiếc = 500.000 VND**; không ghi đủ 52 chiếc vào công nợ. |
| Nhận lần 2 | GR-DEMO-02 nhận **30 chiếc** còn lại | Tổng nhận **80**; PO còn mở **0**. |
| Hóa đơn lần 2 | IV-DEMO-02 cho 30 chiếc, không lập trùng phần trước | Ghi **7.500.000 VND**; tổng giá trị hợp lệ hai hóa đơn **20.000.000 VND**. |

**Nhánh hóa đơn 52 chiếc là phép thử độc lập:** phải khôi phục dữ liệu ở trạng thái sau lần nhận 50 trước khi chạy thử, rồi **không cộng** hóa đơn nháp sai vào tổng công nợ của nhánh thành công. Quy tắc dung sai 0 phải được ký nhận trước khi dùng làm kết quả kỳ vọng; nếu doanh nghiệp có dung sai được phép thì thay dữ liệu test và ngưỡng theo chính sách thực tế.

Ví dụ này giúp process owner xác nhận:

- Khi PO mới duyệt, **80 chiếc đặt mua không biến thành tồn**.
- Khi nhận **50 chiếc**, số PO còn mở **30** được tính từ **lượng đã nhận hợp lệ**.
- Hóa đơn **52 chiếc** chỉ hợp lệ khi đã có căn cứ nhận và dung sai được duyệt; nếu không, phải chặn và lưu lỗi.
- Hạch toán hóa đơn và xác nhận nhập là **hai sự kiện nghiệp vụ**; không được cộng hai lần vào tồn hoặc phải trả.
- Người tạo, người duyệt PO, người xác nhận nhận và người xử lý hóa đơn phải có **quyền phù hợp và nhật ký**.

### 5.3. Những quyết định chưa có thì chưa nên cấu hình diện rộng

Giả sử trưởng kho muốn nhận hàng thiếu và để đơn mở, còn kế toán muốn tự đóng PO khi hóa đơn đã ghi sổ. Nếu chưa thống nhất **điều kiện đóng đơn, xử lý nhận thiếu, quyền người sửa và báo cáo theo dõi**, cấu hình toàn hệ thống sẽ gây lệch số đang mở. Process owner phải chốt cùng hai bên và ghi thành quy tắc có test case. Không chỉ chọn một tùy chọn trong ERP mà không có biên bản quyết định nghiệp vụ.

## 6. Ma trận trách nhiệm khi chốt thiết kế

Phê duyệt quy trình thường liên quan nhiều người. Một mô hình trách nhiệm tham khảo:

| Vai trò | Trách nhiệm chính trong design sign-off |
|---|---|
| **Process owner** | Chịu trách nhiệm tổng thể về thiết kế nghiệp vụ trong phạm vi được giao, ưu tiên thay đổi và xác nhận kết quả vận hành. |
| **Business analyst / process lead** | Viết tài liệu to-be, tổ chức walkthrough, lưu quyết định, duy trì phiên bản và truy vết yêu cầu. |
| **Key user các phòng ban** | Cung cấp trường hợp thực tế, thử ngoại lệ, xác nhận dữ liệu và khả năng thao tác theo vai trò. |
| **Kiến trúc sư giải pháp ERP** | Xác nhận phương án đáp ứng bằng chuẩn/cấu hình/add-on/tùy biến, nêu tác động liên phân hệ và kỹ thuật. |
| **Chủ dữ liệu và quản trị tích hợp** | Chốt nguồn chuẩn, khóa, chất lượng, giao diện, thời điểm đồng bộ và đối soát. |
| **Kiểm soát nội bộ / an toàn thông tin** | Đánh giá phân nhiệm, phân quyền, bảo mật và khả năng truy vết theo yêu cầu áp dụng. |
| **Tài chính/kế toán trưởng** | Phê duyệt nguyên tắc ghi sổ, số dư, công nợ, kiểm soát và báo cáo tài chính có liên quan. |
| **Quản lý dự án / ban chỉ đạo** | Kiểm soát phụ thuộc, tiến độ, ngân sách và giải quyết xung đột vượt thẩm quyền chủ quy trình. |
| **Đội cấu hình và kiểm thử** | Xác nhận tính rõ ràng, khả năng triển khai/test; lập kết quả đối chứng nhưng không tự thay đổi quy tắc nghiệp vụ đã duyệt. |

**Không có một RACI áp dụng chung cho mọi tổ chức.** Cần ban hành bảng trách nhiệm của dự án với **một đầu mối accountable rõ cho từng quyết định**, đồng thời bảo đảm các phê duyệt bắt buộc ở chuyên môn liên quan được thực hiện. Nếu người được ký chỉ là trưởng nhóm cấu hình nhưng không có quyền chốt quy tắc tín dụng hoặc hạch toán, hồ sơ chưa đạt cổng.

## 7. Ma trận truy vết từ quyết định đến cấu hình và kiểm thử

Mọi quyết định trọng yếu cần theo được **yêu cầu → thiết kế → cấu hình → dữ liệu/tích hợp → test case → người nghiệm thu**.

| Requirement ID | Quyết định thiết kế đã duyệt | Đầu việc cấu hình/dữ liệu | Test case UAT | Người ký nhận |
|---|---|---|---|---|
| **REQ-P2P-01** | PO cần duyệt độc lập theo BR-01. | Vai trò, nhóm quyền, tuyến duyệt, nhật ký phê duyệt. | **TC-APP-01:** người lập không tự duyệt; người có quyền duyệt đúng. | Chủ mua hàng, kiểm soát. |
| **REQ-P2P-02** | Chỉ xác nhận GR hợp lệ làm tăng tồn theo BR-02. | Workflow nhận, tồn theo kho/lô, quyền xác nhận. | **TC-GR-01:** nháp không tăng tồn; ghi nhận 50 thì tăng đúng 50. | Trưởng kho. |
| **REQ-P2P-03** | Hóa đơn mua đối chiếu PO–GR với dung sai mẫu 0 theo BR-03/04. | Quy tắc đối chiếu, trạng thái chặn và quyền giải quyết. | **TC-IV-01:** 50 đạt; nhánh 52 bị chặn, không ghi công nợ sai. | Kế toán trưởng. |
| **REQ-P2P-04** | Gửi lặp chứng từ không tạo giao dịch kép theo BR-05. | Khóa nguồn, idempotency/đối soát, log lỗi. | **TC-INT-01:** gửi lặp GR-DEMO-01, tồn vẫn 50. | Chủ kho và tích hợp. |
| **REQ-P2P-05** | Đối tượng nguồn có mã chuẩn và chủ sở hữu theo BR-06. | Ánh xạ đối tượng, dữ liệu mẫu, xử lý trùng. | **TC-DATA-01:** mã hàng/NCC tồn tại duy nhất theo quy tắc. | Chủ dữ liệu. |

Hồ sơ thiếu test case cho một kiểm soát trọng yếu là dấu hiệu thiết kế **chưa đủ kiểm chứng**. Cũng không nên chốt tên field hay endpoint tích hợp một cách võ đoán trước khi kiểm tra API của phiên bản ERP đang dùng; cần khóa **định nghĩa nghiệp vụ**, rồi đội kỹ thuật chuyển thành thiết kế chi tiết có bằng chứng.

### 7.1. Phân biệt ba mức tài liệu

- **Thiết kế quy trình nghiệp vụ (*business process design*):** luồng, quyết định, vai trò, dữ liệu và tiêu chí kết quả; do process owner xác nhận.
- **Thiết kế giải pháp/chức năng (*solution/functional design*):** phân hệ, cấu hình, phương án fit–gap, quyền, màn hình, giao diện, nguồn dữ liệu và ràng buộc sản phẩm; cần chuyên gia kỹ thuật và chủ nghiệp vụ thống nhất.
- **Thiết kế kỹ thuật chi tiết (*technical design*):** bảng ánh xạ, API, lịch đồng bộ, thông số, logic kiểm tra, log và cơ chế phục hồi; do đội kiến trúc/tích hợp quản trị theo baseline nghiệp vụ.

Không yêu cầu process owner ký từng chi tiết máy chủ, nhưng họ phải biết và chấp thuận **hệ quả nghiệp vụ của các lựa chọn kỹ thuật** có tác động, như dữ liệu tồn kho cập nhật chậm một giờ hoặc một luồng được xử lý thủ công khi tích hợp lỗi.

## 8. Cổng quyết định trước cấu hình diện rộng

Một mẫu **Design Readiness Gate** có thể chia thành:

| Điều kiện | Bằng chứng đạt | Ai xác nhận |
|---|---|---|
| Phạm vi và đầu ra | Ranh giới đơn vị/quy trình, mục tiêu, các ca được triển khai và ngoại lệ ngoài phạm vi có tài liệu. | Sponsor/PM và process owner. |
| Quy trình chính và ngoại lệ | Bản to-be có mã phiên bản, walkthrough theo dữ liệu thật hoặc mẫu đại diện, trường hợp ngoại lệ trọng yếu. | Process owner và key user. |
| Fit–gap trọng yếu | Gap bắt buộc đã có quyết định và giải pháp khả thi, chi phí/tác động được ghi. | Process owner, kiến trúc, quản lý dự án. |
| Dữ liệu và tích hợp | Nguồn chuẩn, danh mục đối tượng, điểm trao đổi, thời điểm, chủ trách nhiệm và đối soát rõ ràng. | Chủ dữ liệu và tích hợp. |
| Quyền và kiểm soát | Ma trận quyền, phê duyệt, phân nhiệm, dấu vết và yêu cầu bảo mật đã được rà soát. | Nghiệp vụ và kiểm soát/bảo mật. |
| Báo cáo và ghi sổ | Chỉ tiêu, số dư, nguyên tắc ghi nhận, ngày hiệu lực và người đối chiếu rõ. | Kế toán/chủ báo cáo. |
| Kiểm thử và cutover | Yêu cầu liên kết test case, dữ liệu kiểm thử, điều kiện chấp nhận, các phụ thuộc chuyển đổi đã xác định. | QA/UAT lead, PM và process owner. |
| Phê duyệt và quản lý thay đổi | Biên bản ký nhận, phiên bản đóng băng, issue list và quy trình thay đổi sau chốt. | Người có thẩm quyền theo cơ chế dự án. |

### 8.1. Quy tắc phân loại kết quả cổng

**Đạt:** các điều kiện bắt buộc đã có bằng chứng, vấn đề còn lại không làm thay đổi kết quả của phần cấu hình sắp bắt đầu.

**Đạt có điều kiện trong phạm vi giới hạn:** có vấn đề đã ghi và chấp thuận đúng thẩm quyền, chỉ cho phép cấu hình **phần không phụ thuộc**; quy định rõ điều kiện, người xử lý và hạn trước khi mở rộng. Ví dụ còn chờ xác nhận báo cáo quản trị không ảnh hưởng cơ chế nhập kho có thể cấu hình thử luồng kho, nhưng **chưa chốt phát hành báo cáo quản trị**.

**Chưa đạt:** chưa rõ chủ quy trình, quy tắc kiểm soát trọng yếu, nguồn dữ liệu, điểm ghi sổ, khoảng trống bắt buộc hoặc không có thẩm quyền phê duyệt; **không khởi động cấu hình diện rộng đối với phần bị ảnh hưởng**.

Không dùng chữ ký tổng quát để che một **điểm chặn chưa được xử lý**. Cần nêu cụ thể những gì đã được phép làm, những gì đang chờ và ai quyết định mở khóa.

## 9. Mẫu biên bản chốt thiết kế

Một biên bản có thể áp dụng ngay trong dự án:

| Trường | Ví dụ minh họa |
|---|---|
| **Document ID / version** | TOBE-P2P-01 / v1.2 |
| **Quy trình và phạm vi** | Mua hàng–nhận kho–phải trả; pháp nhân A, kho K01 trong đợt 1 |
| **Mục tiêu nghiệp vụ** | Không hạch toán hóa đơn vượt nhận; kiểm soát phân nhiệm và số PO còn mở |
| **Đầu vào liên kết** | ASIS-P2P-01, FITGAP-P2P-01, REQ-P2P-01…05 |
| **Thiết kế đã xác nhận** | BR-01…07, sơ đồ to-be, dữ liệu, vai trò, báo cáo, giao diện |
| **Demo/prototype** | Mã kịch bản và bằng chứng đã chạy trên phiên bản/edition cụ thể |
| **Điểm chờ** | ISSUE-P2P-04: xác nhận phương án xử lý nhập kho trả lại |
| **Phạm vi được phép cấu hình** | Luồng mua–nhận–hóa đơn đã chốt; nhánh trả hàng chờ duyệt |
| **Process owner** | Người có thẩm quyền của quy trình theo tổ chức |
| **Phê duyệt chuyên môn** | Trưởng kho, kế toán trưởng, chủ dữ liệu, kiểm soát khi áp dụng |
| **Người phê duyệt/cấp quyết định** | Theo ma trận thẩm quyền của dự án |
| **Ngày quyết định và hiệu lực** | Điền khi ký; lưu lịch sử phiên bản |
| **Cơ chế thay đổi** | Mọi CR tác động BR/role/integration/UAT phải phân tích và phê duyệt |

Người phê duyệt cần đọc **đúng phiên bản**. Một xác nhận qua email hoặc hệ thống phê duyệt có thể sử dụng nếu doanh nghiệp chấp thuận và lưu được **người ký, thời điểm, phiên bản, phạm vi và quyết định**. Trường hợp ký có điều kiện phải có điều kiện, hạn hoàn thành và phạm vi được làm rõ.

## 10. Quản lý thay đổi sau khi đã chốt

Trong ERP, thay đổi nhỏ trên quy trình có thể ảnh hưởng nhiều phân hệ. Chẳng hạn đổi điểm ghi nhận hóa đơn từ “đã nhận hàng” sang “đã tạo PO” kéo theo công nợ, tồn, quyền phê duyệt, thiết kế tích hợp, test case và đào tạo. Không cho phép đội cấu hình tự thay thiết kế có chữ ký chỉ vì “cài một tham số nhanh”.

### 10.1. Phân loại thay đổi

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| **Chỉnh tài liệu không đổi hành vi** | Sửa câu chữ, hình minh họa, liên kết mục lục. | Quản lý phiên bản và kiểm tra xác nhận không đổi yêu cầu; theo quy trình tài liệu nội bộ. |
| **Thay đổi nghiệp vụ trong phạm vi** | Thay ngưỡng dung sai, điều kiện phê duyệt, trường bắt buộc. | Yêu cầu thay đổi (CR), đánh giá tác động, người có quyền duyệt, cập nhật test và baseline. |
| **Thay đổi phạm vi/kiến trúc** | Thêm pháp nhân, giữ thêm hệ thống cũ, đổi nguồn chuẩn dữ liệu, thay cách tích hợp. | CR cấp dự án, ngân sách, kế hoạch, kiến trúc, dữ liệu và thời điểm go-live phải được rà soát. |
| **Sửa lỗi so với thiết kế đã duyệt** | Cấu hình cho phép tự duyệt trái với BR-01. | Ghi defect, sửa để đạt baseline, kiểm thử lại; nếu muốn đổi baseline phải có CR. |

Một CR đạt yêu cầu nên có **mã, lý do, yêu cầu/thiết kế bị ảnh hưởng, lựa chọn, mức rủi ro, ước lượng công và chi phí, phụ thuộc, test cần sửa/chạy lại, người phê duyệt và ngày hiệu lực**.

### 10.2. Ví dụ phân tích tác động

Giả sử sau sign-off có đề xuất nâng dung sai hóa đơn từ **0** lên **2 chiếc**:

- **Quy trình:** hóa đơn 52 chiếc khi đã nhận 50 có thể chuyển từ chặn sang xử lý theo ngưỡng được duyệt; còn cần làm rõ điều kiện và ngoại lệ vượt ngưỡng.
- **Kế toán:** phải xác định được phần chênh phản ánh thế nào trong công nợ và tài khoản chờ, không mặc định tự ghi nhận giá trị chưa có căn cứ.
- **Quyền:** người nào được phê duyệt ngoại lệ; người lập hóa đơn có được đồng thời duyệt không?
- **Dữ liệu/tích hợp:** mã lý do, trạng thái lỗi, số lượng nhận–hóa đơn và báo cáo đối soát.
- **Kiểm thử:** sửa kỳ vọng **TC-IV-01**, thêm các ca đúng bằng ngưỡng, vượt ngưỡng và không được tự duyệt.
- **Đào tạo/cutover:** cập nhật thao tác kế toán, biện pháp đối soát và hướng dẫn trước go-live.

Process owner và chuyên môn liên quan phải ký duyệt CR rồi mới thay cấu hình chung. Không coi việc đổi giá trị một ô nhập liệu là thay đổi không có tác động.

## 11. Bàn giao thiết kế đã chốt sang các nhóm triển khai

Sau cổng thiết kế, cần bàn giao **bản chuẩn** đến các đầu mối:

| Nhóm nhận | Điều họ cần từ thiết kế |
|---|---|
| **Cấu hình ERP** | Quy tắc, trạng thái chứng từ, quyền, cấu hình phân hệ, quyết định fit–gap và phạm vi được phép thực hiện. |
| **Tích hợp** | Sự kiện nguồn–đích, mã định danh, thời điểm, độ trễ, retry/chống trùng, báo lỗi và đối soát. |
| **Dữ liệu** | Nguồn chuẩn, mã, trường bắt buộc, quy tắc làm sạch, dữ liệu mở, số dư và người ký đối soát. |
| **Kiểm thử** | Test case đầu cuối, ngoại lệ, kết quả kỳ vọng, ngưỡng chấp nhận, người dùng đại diện và quyền. |
| **Bảo mật/kiểm soát** | Ma trận truy cập, phân nhiệm, nhật ký, chính sách giữ dữ liệu và các ca chặn quyền. |
| **Đào tạo/chuyển đổi** | SOP, thay đổi so với as-is, vai trò, dữ liệu mẫu, ca thực hành, kế hoạch cutover và đầu mối hỗ trợ. |
| **Vận hành sau go-live** | Cách phân loại lỗi, chủ quy trình, các kiểm soát cần giám sát, báo cáo đối soát, SLA và hướng dẫn chuyển cấp. |

**Kiểm thử liên phòng ban** phải dùng các quy tắc đã được ký chốt. Nếu phát hiện khác thiết kế thì mở lỗi; nếu phát hiện thiết kế không đáp ứng nghiệp vụ thì mở CR có phân tích tác động. Phân biệt hai trường hợp giúp dự án quản lý đúng thời hạn, công việc và trách nhiệm.

## 12. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ xin chữ ký trên lưu đồ khái quát. | Khi cấu hình mới tranh luận về ngoại lệ, vai trò và điểm ghi nhận. | Bổ sung ma trận quy tắc, dữ liệu, quyền, test và bằng chứng walkthrough. |
| Để riêng CNTT/nhà cung cấp quyết định quy tắc nghiệp vụ. | Quy trình không được chủ sử dụng/kiểm soát chấp thuận. | Process owner và người có thẩm quyền phê duyệt cùng chuyên môn liên quan. |
| Thiếu trường hợp ngoại lệ. | Giao dịch sai vẫn hoàn tất; lỗi dữ liệu/tích hợp bị bỏ qua. | Test luồng sai, hủy, trả, lặp, chờ duyệt, mất kết nối và dữ liệu đến muộn. |
| Một phòng ban chốt quy trình liên phòng ban. | Kho tăng tồn nhưng kế toán không nhận hoặc công nợ ghi trước khi hàng đến. | Walkthrough đầu cuối, ký các điểm giao trách nhiệm. |
| Cấu hình trước rồi mới hỏi chủ quy trình. | Mất công làm lại, mở rộng lỗi trên nhiều đơn vị, trễ UAT. | Dùng prototype giới hạn để kiểm chứng; mở rộng sau cổng thiết kế. |
| Đánh dấu gap “sẽ phát triển” là đã xử lý. | Không có kế hoạch chi phí, kiểm thử và bảo trì. | Quyết định giải pháp, chủ, nguồn lực, thời hạn và bằng chứng rõ. |
| Chốt quy trình nhưng chưa xác định nguồn dữ liệu chuẩn. | Mã trùng, công nợ không khớp hoặc hai hệ thống cùng được sửa dữ liệu. | Chốt dữ liệu/master owner và quy tắc đồng bộ theo trường đối tượng. |
| Đổi quy trình bằng tin nhắn mà không cập nhật baseline. | UAT, hướng dẫn và cấu hình kiểm tra các phiên bản khác nhau. | Ghi CR, đánh giá tác động, cập nhật và công bố phiên bản mới. |
| Ký “đạt có điều kiện” nhưng không có hạn đóng. | Điểm chặn kéo đến go-live mà không ai chịu trách nhiệm. | Ghi issue, người xử lý, mốc và giới hạn được phép triển khai. |

## 13. Bài tập áp dụng: có đủ điều kiện mở rộng cấu hình chưa?

Một doanh nghiệp chuẩn bị triển khai ERP cho mua hàng, kho và công nợ ở hai kho. Nhóm cấu hình đã xây prototype luồng PO → nhận hàng → hóa đơn. Process owner nhận bản vẽ và được đề nghị ký **“chốt để cấu hình cho cả hai kho”**. Dữ kiện của buổi duyệt:

1. Luồng mua hàng và nhận hàng bình thường chạy được trên một kho.
2. Chưa thống nhất **người tạo PO có được tự duyệt** khi số tiền nhỏ hay không.
3. Kho thứ hai có hàng quản lý theo lô, nhưng bản demo chưa thử **hàng nhập thiếu, trả nhà cung cấp và mã lô bị thiếu**.
4. Hóa đơn mua đang được phép ghi nhận khi chưa có GR; kế toán yêu cầu phải **đối chiếu PO–GR–hóa đơn** trước ghi sổ.
5. Một phần mã hàng đến từ hệ thống cũ, chưa có nguồn chuẩn và bảng ánh xạ được xác nhận.
6. Đội cấu hình cho biết có thể sửa workflow, nhưng chưa dự toán công việc, cập nhật ma trận quyền hoặc test case.

**Yêu cầu:**

1. Có nên cấp sign-off **không điều kiện** để cấu hình diện rộng cho cả hai kho ngay không? Giải thích dựa trên **cổng thiết kế**.
2. Liệt kê ít nhất **bốn điều kiện phải giải quyết**, nêu người phụ trách và bằng chứng cần có.
3. Đề xuất một phạm vi cấu hình hoặc thử nghiệm **có điều kiện** mà dự án có thể thực hiện trong lúc chờ giải quyết, nếu phù hợp.
4. Với quy tắc đối chiếu PO–GR–hóa đơn, viết một test case đủ kiểm chứng bằng dữ liệu ví dụ **PO 80 chiếc × 250.000 VND, đã nhận 50 chiếc**, hóa đơn 50 và nhánh 52 chiếc với dung sai 0.
5. Viết một dòng biên bản chốt thiết kế thể hiện **phần đã duyệt, phần chờ và người quyết định tiếp theo**.

### Hướng tự đối chiếu

**Câu 1:** **Chưa đủ điều kiện** ký không điều kiện cho cả hai kho. Có các rủi ro chặn về phân nhiệm phê duyệt, đặc thù quản lý lô, quy tắc ghi công nợ và dữ liệu chuẩn. Prototype của một kho chưa xác nhận hết các luồng của hai kho.

**Câu 2 – ví dụ:**

| Vấn đề còn mở | Chủ xử lý/xác nhận | Bằng chứng cần có |
|---|---|---|
| Quyền tạo và duyệt PO | Chủ mua hàng, kiểm soát nội bộ | Ma trận vai trò/SoD và test người tạo bị chặn khi không có quyền. |
| Nhập thiếu, trả hàng, quản lý lô | Chủ kho của cả hai kho | Walkthrough và kịch bản kho có đủ kiểm tra tồn chi tiết theo lô. |
| Quy tắc ba chứng từ và thời điểm công nợ | Kế toán trưởng, chủ mua hàng | Quy tắc ký duyệt và UAT hóa đơn hợp lệ/không hợp lệ. |
| Nguồn chuẩn và ánh xạ mã hàng | Chủ dữ liệu, nhóm di chuyển | Data dictionary, bảng ánh xạ, đối soát và xử lý mã trùng. |
| Khả năng cấu hình, công sức và kiểm thử lại | Kiến trúc/ERP lead và PM | Fit–gap solution, ước lượng, kế hoạch và test liên quan. |

**Câu 3:** Có thể tiếp tục **prototype giới hạn** luồng chuẩn ở kho đầu, hoặc cấu hình những phần đã được chốt và **không phụ thuộc** các quyết định còn mở. Chưa mở chung quyền, quy tắc ghi sổ hoặc giải pháp quản lý lô trên cả hai kho. Phạm vi cho phép phải được ghi trong biên bản và không dùng như phê duyệt go-live.

**Câu 4:** Sau GR nhận 50, PO còn **30 chiếc**, giá trị đã nhận **12.500.000 VND**. IV 50 chiếc đạt điều kiện mẫu; IV 52 chiếc vượt số nhận **2 chiếc = 500.000 VND** phải bị chặn và ghi lý do, không tăng tồn hoặc công nợ sai. Hai nhánh thử **độc lập**, không cộng cả hai hóa đơn.

**Câu 5:** Ví dụ: “**TOBE-P2P-01 v1.2:** chấp nhận luồng PO–nhận cơ bản cho thử cấu hình giới hạn tại kho A; chưa phê duyệt cấu hình diện rộng tại kho B và ghi sổ hóa đơn. Chủ mua hàng/kế toán trưởng/chủ dữ liệu phải chốt SoD, đối chiếu ba chứng từ, mã hàng và ca quản lý lô trước ngày được PM ghi trên issue register; process owner và các cấp liên quan ký lại khi các điều kiện đã đạt.”

## 14. Checklist trước khi gửi hồ sơ cho process owner ký

- [ ] Tài liệu có mã, phiên bản, ngày, quy trình, pháp nhân/kho, người sở hữu và ranh giới phạm vi rõ chưa?
- [ ] Luồng chính và tất cả ngoại lệ trọng yếu đã được diễn giải bằng sự kiện, trạng thái và dữ liệu cụ thể chưa?
- [ ] Đã xác định ai tạo, ai duyệt, ai ghi nhận, ai đối soát và ai hỗ trợ; các xung đột phân nhiệm được xử lý chưa?
- [ ] Quy tắc giá, lượng, hạn mức, dung sai, ghi sổ, ngày hiệu lực, hủy/trả và quyền sửa có trường hợp kiểm thử chưa?
- [ ] Các fit–gap bắt buộc có phương án, bằng chứng đáp ứng, phạm vi, chi phí và chủ xử lý chưa?
- [ ] Nguồn dữ liệu chuẩn, khóa mã, luồng tích hợp, điểm đồng bộ, chống trùng và đối soát đã được xác nhận chưa?
- [ ] Yêu cầu phi chức năng, bảo mật, báo cáo, lưu lịch sử và hỗ trợ sau triển khai đã được đánh giá chưa?
- [ ] Mỗi quyết định trọng yếu đã gắn mã yêu cầu, thiết kế, đầu việc cấu hình và test case UAT chưa?
- [ ] Biên bản ghi rõ người có thẩm quyền, phạm vi duyệt, điều kiện còn mở, hạn và giới hạn được phép cấu hình chưa?
- [ ] Đã công bố baseline và quy trình CR, có cơ chế kiểm soát sửa đổi sau khi ký chưa?
- [ ] Những vấn đề có thể chặn go-live đã có điều kiện đóng và được chuyển cho PM quản lý chưa?

**Đầu ra cần đạt:** bộ thiết kế **to-be đã được process owner và các bên có thẩm quyền liên quan ký nhận theo đúng phạm vi**, gồm sơ đồ, quy tắc, vai trò, dữ liệu, giao diện, báo cáo, test case và nhật ký quyết định. Khi đội dự án có **một baseline rõ ràng và cổng sẵn sàng được xác nhận**, cấu hình ERP diện rộng mới có cơ sở để triển khai nhất quán và kiểm thử từ nghiệp vụ đến dữ liệu, phân quyền, tích hợp, cutover và vận hành.
