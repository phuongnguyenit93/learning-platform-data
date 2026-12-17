# Kiểm chứng biến thể địa phương về tiền tệ, thuế, hóa đơn và biểu mẫu theo yêu cầu đã được xác nhận

## 1. Mục tiêu của lab và vì sao bản địa hóa cần đối chứng

Trong dự án **ERP_IMPLEMENTATION**, một nền tảng có thể đáp ứng tốt các quy trình chuẩn nhưng chưa chắc phù hợp với từng pháp nhân, quốc gia hoặc đơn vị kinh doanh. Những khác biệt thường xuất hiện ở **đồng tiền ghi sổ và giao dịch, cách xác định thuế, hóa đơn/chứng từ, mẫu biểu và kết nối với hệ thống địa phương**. Một bản trình diễn thao tác tạo đơn thành công không chứng minh toàn bộ luồng hạch toán, phát hành, báo cáo và đối soát đáp ứng yêu cầu.

Trong chương **Lab và đối chứng**, nhiệm vụ là kiểm chứng **biến thể địa phương theo yêu cầu đã được xác nhận**, so sánh những giải pháp ERP trên một bộ dữ liệu và tiêu chí nhất quán, rồi ghi lại bằng chứng để phục vụ lựa chọn giải pháp, khảo sát chênh lệch (*fit-gap*), phạm vi đối tác, kiểm thử và nghiệm thu.

Sau bài học, người học có thể:

1. Xác định yêu cầu bản địa hóa theo pháp nhân, loại giao dịch, thời điểm hiệu lực và thẩm quyền xác nhận.
2. Thiết kế ca kiểm chứng về tiền tệ, thuế, hóa đơn, biểu mẫu và các trường hợp ngoại lệ.
3. So sánh năng lực chuẩn, cấu hình, phần mở rộng và tích hợp bằng **kết quả quan sát có thể đối soát**.
4. Tách **đã chứng minh**, **chưa chứng minh** và **không đáp ứng** khi chấm điều kiện bắt buộc.
5. Truy vết kết quả lab đến triển khai, phân quyền, di chuyển dữ liệu, kiểm thử liên phòng ban, cutover và hỗ trợ vận hành.

**Nguyên tắc nền tảng:** Lab không tự đặt ra quy định thuế hoặc hóa đơn. Nghĩa vụ áp dụng phải được chuyên gia có thẩm quyền xác nhận dựa vào **địa bàn, pháp nhân, loại giao dịch và thời điểm cụ thể**. Các con số và quy tắc trong ví dụ của bài là **giả định giảng dạy**, không đại diện quy định pháp luật hiện hành.

## 2. Biến thể địa phương là gì?

**Biến thể địa phương (localization variant)** là sự khác biệt trong xử lý, kiểm soát hoặc trình bày nghiệp vụ do địa bàn hoạt động, chính sách của pháp nhân, loại giao dịch, điều kiện hợp đồng hoặc quy định áp dụng. Một nhóm biến thể có thể liên quan đến nhiều phân hệ của ERP.

| Nhóm | Ví dụ cần kiểm chứng | Người xác nhận chủ chốt |
| --- | --- | --- |
| **Tiền tệ** | Tiền giao dịch, tiền ghi sổ, tỷ giá/ngày áp dụng, làm tròn, tất toán và báo cáo | Kế toán trưởng, Tài chính hoặc Kho bạc |
| **Thuế** | Phân loại giao dịch, mã thuế, căn cứ tính, điều chỉnh, báo cáo và thời điểm áp dụng | Chuyên gia Thuế/Kế toán, Pháp chế khi cần |
| **Hóa đơn** | Trường bắt buộc, trạng thái phát hành, đánh số, xác thực/ký, điều chỉnh, lưu trữ | Chủ quy trình hóa đơn, Thuế/Kế toán và IT |
| **Biểu mẫu** | Thông tin pháp nhân, ngôn ngữ, định dạng ngày/số, bố cục, phân quyền xuất | Process owner và người ký duyệt mẫu |
| **Kết nối bên ngoài** | Dịch vụ hóa đơn điện tử, ngân hàng, hệ thống đối tác, nền tảng báo cáo tại địa phương | IT/integration owner cùng chủ nghiệp vụ |

Phân biệt ba loại lý do đằng sau yêu cầu:

- **Nghĩa vụ bắt buộc:** Yêu cầu áp dụng theo quy định hoặc điều kiện hợp đồng đã xác minh.
- **Chính sách quản trị:** Quy tắc nội bộ đã được doanh nghiệp phê duyệt, trong phạm vi pháp luật cho phép.
- **Lựa chọn trải nghiệm:** Giao diện, ngôn ngữ phụ, cách xuất thuận tiện, có thể đưa sang giai đoạn sau nếu không ảnh hưởng điều kiện go-live.

Chẳng hạn, hỗ trợ hai đồng tiền trên bảng giá là một năng lực. Nhưng **ghi nhận công nợ ngoại tệ đúng, xác định chênh lệch tỷ giá khi tất toán và đối soát sổ cái** là tập yêu cầu khác cần được thử riêng. Tương tự, khả năng xuất PDF không chứng minh rằng ERP đáp ứng quy trình hóa đơn điện tử trong địa bàn cụ thể.

## 3. Đóng băng phạm vi yêu cầu trước khi mở lab

Đối chứng có ý nghĩa khi hai nền tảng được thử theo **một danh mục yêu cầu đã được phê duyệt**. Mỗi yêu cầu cần có mã, phiên bản và điều kiện chứng minh.

| Trường | Nội dung cần ghi |
| --- | --- |
| ID và phiên bản | Ví dụ LOC-CUR-01 v1.0; không chỉ ghi “đa tiền tệ” |
| Phạm vi | Pháp nhân, quốc gia/khu vực, loại giao dịch, kênh, đơn vị và giai đoạn |
| Quy tắc và thời điểm | Điều kiện áp dụng, ngày hiệu lực, ngoại lệ, kỳ hạch toán |
| Căn cứ | Tài liệu/quy định/chính sách đã kiểm tra, nguồn và ngày xác nhận |
| Mức ưu tiên | Must/Should/Could và hệ quả nếu không đáp ứng trước go-live |
| Đầu vào và kỳ vọng | Dữ liệu thử, phép tính, trạng thái, đầu ra và tiêu chí đối soát |
| Trách nhiệm | Owner nghiệp vụ, người chấp thuận, owner IT và người chạy test |
| Truy vết | Kịch bản, fit-gap, quyết định, hạng mục SOW, bằng chứng và UAT |

### 3.1. Danh mục yêu cầu minh họa

| ID | Yêu cầu được kiểm chứng | Kết quả cần chứng minh |
| --- | --- | --- |
| **LOC-CUR-01** | Giao dịch ngoại tệ trong pháp nhân dùng đồng tiền ghi sổ khác | Chứng từ có số gốc, số ghi sổ, tỷ giá, ngày hiệu lực và bút toán đúng |
| **LOC-CUR-02** | Tất toán công nợ với tỷ giá khác ngày ghi nhận | Số dư được khớp, chênh lệch tỷ giá được xử lý đúng chính sách |
| **LOC-TAX-01** | Chọn và tính thuế theo từng loại giao dịch đã xác nhận | Mã thuế, căn cứ, tiền thuế và bút toán/báo cáo đúng |
| **LOC-TAX-02** | Điều chỉnh hoặc trả hàng liên quan chứng từ đã lập | Tham chiếu chứng từ, tiền thuế, báo cáo và dấu vết điều chỉnh |
| **LOC-INV-01** | Phát hành và nhận trạng thái hóa đơn theo luồng áp dụng | Trường, mã tham chiếu, kết quả, retry, từ chối và đối soát |
| **LOC-FRM-01** | Xuất biểu mẫu theo pháp nhân và ngôn ngữ | Mẫu được ký duyệt, số liệu đúng, quyền xuất và bố cục đạt |

Nếu một yêu cầu còn thiếu căn cứ về hiệu lực hoặc chưa rõ loại giao dịch, ghi **Pending validation** và giao người xác nhận. Không thể thay thế bằng câu “vendor nói đã triển khai trong nước”. Khi quy định, phiên bản ERP hoặc chính sách thay đổi, cập nhật baseline và đánh giá tác động trước khi kết luận.

### 3.2. Điều kiện pháp lý được xác minh như thế nào?

Thuế, hóa đơn, nội dung chứng từ và cách dùng ngoại tệ chịu quy định khác nhau theo địa bàn, thời điểm và đối tượng. Người phụ trách cần lưu **nguồn chính thức đang có hiệu lực**, chính sách nội bộ liên quan, ngày rà soát, phạm vi và chữ ký xác nhận của chuyên gia Thuế/Kế toán/Pháp chế. Lab dùng chính **quy tắc đã chốt** làm expected result. Nếu chưa có, chỉ được chạy thử khả năng kỹ thuật ở mức giả định và ghi giới hạn, chưa đánh dấu “đáp ứng pháp luật”.

## 4. Thiết lập môi trường đối chứng công bằng

Cần dùng **cùng bộ kịch bản và dữ liệu** giữa các nền tảng, đồng thời lưu những điều kiện khác nhau có ảnh hưởng kết quả.

| Điều kiện | Quy tắc đối chứng |
| --- | --- |
| Dữ liệu | Cùng pháp nhân mẫu, khách hàng, mã hàng, số lượng, đơn giá, đồng tiền, tỷ giá và kết quả kỳ vọng |
| Quy trình | Cùng điểm bắt đầu/kết thúc; chạy đủ luồng từ chứng từ tới ghi sổ và đối soát |
| Phiên bản sản phẩm | Ghi bản phát hành, module và giấy phép đang thử, không kết luận cho phiên bản khác |
| Quyền và vai trò | Cùng ma trận user tạo, duyệt, phát hành, tra cứu và điều chỉnh |
| Tích hợp | Cùng hợp đồng dữ liệu; nếu dùng giả lập thì ghi rõ độ bao phủ |
| Cách đánh giá | Cùng bước, ngưỡng, trạng thái Pass/Fail/Partial/Unverified/Blocked và người xác nhận |
| Bằng chứng | Xuất dữ liệu, log, hình chứng từ, cấu hình, báo cáo, kết quả đối soát, ngày thử |

Phân biệt **demo quan sát được** với **POC chứng minh trên bộ dữ liệu đã duyệt**. Một demo do vendor chuẩn bị có thể cho thấy khả năng giao diện nhưng chưa đủ kiểm tra ca thiếu tỷ giá, timeout, hóa đơn bị từ chối hoặc dữ liệu đối soát. Sandbox giả lập dịch vụ hóa đơn có thể chứng minh **giao thức kỹ thuật**; chưa tự chứng minh sự chấp thuận của dịch vụ thật hoặc nghĩa vụ pháp lý.

## 5. Tiền tệ: thử từ đơn hàng đến hạch toán và tất toán

### 5.1. Những khái niệm không được gộp

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Transaction currency** | Đồng tiền thể hiện giá trị giao dịch gốc |
| **Functional/ledger currency** | Đồng tiền ghi nhận sổ theo thiết kế pháp nhân đã được phê duyệt |
| **Reporting currency** | Đồng tiền để trình bày báo cáo nếu tổ chức có yêu cầu riêng |
| **Exchange rate type/date** | Loại nguồn tỷ giá và ngày áp dụng theo nghiệp vụ |
| **Realized/unrealized FX difference** | Chênh lệch khi thanh toán hoặc đánh giá lại, theo chính sách kế toán áp dụng |
| **Rounding rule** | Số chữ số thập phân, thứ tự tính và nơi xử lý sai số làm tròn |

Không coi việc ERP có danh sách VND, USD, EUR là đã đáp ứng. Cần thử **giao dịch → hóa đơn → bút toán công nợ → thanh toán → đối soát → báo cáo**.

### 5.2. Bộ ca kiểm chứng

1. Tạo đơn và hóa đơn bằng đồng tiền khác đồng tiền ghi sổ, kiểm tra số tiền gốc/quy đổi và tỷ giá tại mốc đã ký.
2. Thử tỷ giá đúng ngày, ngày nghỉ, ngày trước/sau thay đổi tỷ giá và trường hợp thiếu tỷ giá.
3. Tính theo từng dòng và cả chứng từ có nhiều dòng, chiết khấu, số lượng lẻ; so sánh quy tắc làm tròn.
4. Nhận thanh toán toàn phần, từng phần và thanh toán tại tỷ giá khác; kiểm tra số dư còn mở và chênh lệch.
5. Đánh giá lại cuối kỳ cho khoản mục thuộc phạm vi, kiểm tra bút toán và quy tắc đảo/điều chỉnh đã phê duyệt.
6. Đối soát cùng chứng từ trên phân hệ bán hàng, công nợ, sổ cái và báo cáo đa tiền tệ.
7. Thử hủy, hoàn tiền, trả hàng hoặc điều chỉnh khi chứng từ gốc là ngoại tệ.

**Làm tròn là một phần của yêu cầu nghiệp vụ.** Hệ thống có thể tính theo dòng rồi cộng hoặc cộng số chưa làm tròn rồi làm tròn ở cấp tổng. Hai cách có thể cho kết quả khác ở số lẻ. Lab phải xác định **cách tính được phê duyệt** và nơi ghi chênh lệch; không chỉ so sánh số cuối rồi bỏ qua bút toán.

## 6. Thuế: thử phân loại nghiệp vụ, cách tính và điều chỉnh

Thuế phụ thuộc pháp nhân, địa bàn, loại hàng/dịch vụ, giao dịch, đối tượng mua/bán và thời điểm. Không nên chỉ thử một mã thuế với một giá trị.

| Nhóm ca | Cần chứng minh |
| --- | --- |
| Phân loại | Quy tắc chọn mã thuế theo loại giao dịch và các trường xác định |
| Giá trước thuế | Căn cứ tính, số thuế, tổng tiền, hạch toán, báo cáo |
| Giá đã bao gồm thuế | Cách tách giá và thuế, làm tròn ở dòng/tổng |
| Nhiều mức/chế độ | Nhiều dòng có mã thuế khác nhau và tổ hợp của chúng |
| Ngoại lệ | Chiết khấu, phụ phí, hoàn trả, hủy/điều chỉnh theo chính sách áp dụng |
| Hiệu lực | Giao dịch trước/sau ngày thay đổi quy tắc, dữ liệu cũ vẫn truy vết được |
| Quyền và audit | Ai sửa mã thuế, ai phê duyệt, thông tin lịch sử cần lưu |
| Đối soát | Chứng từ, sổ, báo cáo thuế và các tham chiếu liên quan khớp đúng |

**Thuế suất 0, miễn thuế và không chịu thuế không mặc nhiên giống nhau.** Chúng có thể cần mã phân loại, cách hiển thị và cách báo cáo khác theo quy định áp dụng. Không gán cùng một mã chỉ vì phép tính số tiền thuế ở một giao dịch đều ra 0.

Khi thiếu trường để xác định thuế, kiểm tra hệ thống cảnh báo, chặn hoặc chuyển xử lý theo quy tắc **được duyệt**, thay vì tự chọn mã mặc định không phù hợp. Nếu người dùng sửa mã thuế sau ghi sổ, kiểm chứng cơ chế điều chỉnh, quyền và dấu vết; không thử sửa trực tiếp chứng từ đã phát hành ngoài quy trình đã chốt.

## 7. Hóa đơn: thử vòng đời chứng từ, dịch vụ ngoài và chống trùng

Khả năng in PDF là một phần nhỏ của bài toán. Với hóa đơn điện tử hoặc hệ thống phát hành bên ngoài, cần xác nhận luồng đầy đủ theo yêu cầu đã ký:

| Lớp | Điểm cần kiểm chứng |
| --- | --- |
| Nội dung hóa đơn | Trường bắt buộc của bên bán, bên mua, dòng hàng, tiền tệ, thuế và tham chiếu |
| Đánh số/định danh | Tính duy nhất, phạm vi áp dụng, quản lý chuỗi, phân quyền và đồng thời |
| Phê duyệt/phát hành | Trạng thái tạo, duyệt, ký/xác thực và gửi theo luồng áp dụng |
| Kết nối | Xác thực, hợp đồng dữ liệu, phản hồi, mã giao dịch, lỗi và giám sát |
| Trạng thái cuối | Phân biệt đã tạo, đã gửi, đang xử lý, được xác nhận, bị từ chối và đã điều chỉnh |
| Retry/idempotency | Sau timeout không phát sinh thêm chứng từ có hiệu lực ngoài quy tắc |
| Điều chỉnh và lưu trữ | Tham chiếu chứng từ gốc, quyền thay đổi, truy vết, cách tra cứu và lưu giữ |
| Đối soát | Trạng thái và số chứng từ ở ERP, dịch vụ phát hành và sổ kế toán khớp |

**HTTP 200 không đồng nghĩa hóa đơn đã được phát hành hợp lệ.** Có giao diện trả về trạng thái “đã nhận yêu cầu” nhưng chưa xử lý xong. Cần ghi rõ bước nào là **kết quả cuối** và cách kiểm tra lại khi thiếu phản hồi.

Các ca lỗi phải có:

- Gửi cùng chứng từ hai lần do nhấn nút hoặc retry sau timeout.
- Bên ngoài đã nhận nhưng phản hồi bị mất; ERP tra cứu trạng thái trước khi quyết định phát lại.
- Bên ngoài từ chối vì thiếu dữ liệu; hiển thị lỗi, owner sửa, quyền sửa, phát lại có kiểm soát.
- Hóa đơn cần điều chỉnh/hủy/trả hàng; liên kết chứng từ gốc theo phương án được xác nhận.
- Phát hành đồng thời hoặc rơi vào thời điểm thay đổi mẫu/dãy số.
- Chứng từ khác tiền ghi sổ; kiểm chứng cách thể hiện tiền và tỷ giá theo yêu cầu đã ký.

Thực hiện thử nghiệm ở môi trường được phép với dữ liệu mô phỏng; tránh phát hành chứng từ có hiệu lực thật để thử lỗi khi chưa có quyền và quy trình xử lý.

## 8. Biểu mẫu: đúng nội dung, trình bày, phân quyền và phiên bản

Biểu mẫu có thể là hóa đơn bản thể hiện, đơn mua, phiếu kho, chứng từ điều chỉnh, mẫu đối soát hoặc báo cáo địa phương.

| Khía cạnh | Nội dung đối chứng |
| --- | --- |
| Pháp nhân | Tên, địa chỉ, mã định danh, chi nhánh, thông tin liên hệ và các trường đã xác nhận |
| Ngôn ngữ | Tiếng Việt/ngôn ngữ khác, dấu, Unicode, nhãn, ký tự đặc biệt |
| Số và tiền | Dấu tách hàng nghìn, thập phân, ký hiệu đồng tiền, số âm, chữ số hiển thị |
| Ngày/giờ | Định dạng, múi giờ, cách nhận diện ngày không mơ hồ |
| Nhiều trang | Dòng dài, lặp tiêu đề, tổng kết, không mất thông tin khi in/xuất |
| Kênh xuất và quyền | PDF, bảng tính, email, hạn chế quyền xem dữ liệu nhạy cảm |
| Số liệu | Tổng, thuế, quy đổi và tham chiếu khớp dữ liệu hệ thống |
| Hiệu lực | Áp dụng đúng mẫu theo pháp nhân, loại chứng từ và ngày hiệu lực |

Cùng một số có thể được trình bày theo hai quy ước như **1.234.567,89** hoặc **1,234,567.89**. Lab phải chứng minh đổi cách hiển thị không đổi **giá trị số nội bộ**. Tương tự, ngày **03/04/2026** có thể bị hiểu khác nhau; dữ liệu trao đổi API phải dùng định dạng thời gian theo hợp đồng đã thống nhất và chỉ áp dụng kiểu địa phương ở lớp hiển thị.

Với hai pháp nhân dùng mẫu khác nhau, cần thử hệ thống tự chọn **đúng mẫu theo pháp nhân**, không dựa vào thao tác tải PDF rồi sửa tay tên doanh nghiệp trước khi gửi.

## 9. Tình huống tính toán xuyên suốt: hóa đơn ngoại tệ

### 9.1. Bộ dữ liệu giả định của lab

**Đây là dữ liệu hoàn toàn mô phỏng, không khẳng định mức thuế, quy tắc tỷ giá hay hóa đơn hợp pháp mặc định tại Việt Nam.** Giả sử pháp nhân **VN01** có đồng tiền ghi sổ VND, bán hai sản phẩm cho khách với đồng tiền giao dịch USD. Nhóm nghiệp vụ đã phê duyệt riêng cho lab:

| Điều kiện | Giá trị mô phỏng |
| --- | ---: |
| ID đơn / hóa đơn thử | SO-LAB-008 / INV-LAB-008 |
| Số lượng | 2 sản phẩm |
| Đơn giá chưa thuế | 50,00 USD / sản phẩm |
| Thuế suất để thử phép tính | 10% |
| Tỷ giá ghi nhận hóa đơn | 25.000 VND/USD |
| Tỷ giá khi nhận đủ tiền | 25.200 VND/USD |
| Làm tròn tiền ghi sổ của ca này | Đến đơn vị VND |
| Chiết khấu, phí ngân hàng và hoàn trả | Không phát sinh |

**Kết quả kỳ vọng tại thời điểm lập hóa đơn:**

| Chỉ tiêu | USD | VND tại tỷ giá 25.000 |
| --- | ---: | ---: |
| Giá trước thuế | 2 × 50 = **100,00** | 100 × 25.000 = **2.500.000** |
| Thuế mô phỏng | 100 × 10% = **10,00** | 10 × 25.000 = **250.000** |
| Tổng thanh toán | **110,00** | **2.750.000** |

Theo mô hình sổ thử đơn giản, công nợ phải thu **110 USD / 2.750.000 VND** gồm doanh thu thử **2.500.000 VND** và thuế đầu ra mô phỏng **250.000 VND**. Tên và mã tài khoản thực tế phải theo sơ đồ tài khoản đã được doanh nghiệp duyệt.

Giả sử khách thanh toán đầy đủ **110 USD**, tiền được nhận/quy đổi theo tỷ giá thử **25.200 VND/USD**, không có phí hay phần còn mở:

\[
\text{Giá trị thu theo tiền ghi sổ}=110\times25.200=2.772.000\ \text{VND}
\]

\[
\text{Chênh lệch khi tất toán}=2.772.000-2.750.000=\mathbf{22.000\ VND}
\]

Theo **chính sách giả định của ca thử**, đây là chênh lệch có lợi khi thu khoản phải thu ngoại tệ. Hệ thống cần đóng công nợ **110 USD**, đưa số dư gốc về **0 USD** và thể hiện khoản chênh **22.000 VND** theo tài khoản đã phê duyệt. Không suy ra mọi khoản thu thực tế phải dùng đúng cách chọn tỷ giá này.

### 9.2. Những điểm phải kiểm tra ngoài phép tính

1. ERP lưu đồng thời số gốc, số quy đổi và tỷ giá/ngày áp dụng; có thể truy vết người thay đổi.
2. Mã thuế của **ca mô phỏng** được chọn đúng; các dòng hóa đơn và báo cáo thử cho kết quả 100/10/110 USD.
3. Dữ liệu chuyển tới dịch vụ hóa đơn thử mang ID nguồn, trường thuế, tiền tệ và tham chiếu cần thiết theo hợp đồng dữ liệu.
4. Trạng thái “đã gửi” được phân biệt với “đã được xác nhận” nếu mô hình tích hợp có bước xác nhận riêng.
5. Biểu mẫu theo pháp nhân VN01 hiển thị giá trị, ngôn ngữ và dấu thập phân đúng mẫu đã ký.
6. Khi thanh toán, sổ công nợ và báo cáo đối soát thể hiện hết số dư và bút toán chênh lệch.

Trường hợp thiếu tỷ giá, thu một phần, hóa đơn bị từ chối, gửi lại sau timeout hoặc điều chỉnh chứng từ gốc phải có ca riêng. **Không dùng phép tính đúng để kết luận toàn bộ nghiệp vụ pháp lý và tích hợp đã đúng.**

## 10. Danh mục ca kiểm chứng có thể truy vết

Một test case nên ghi **ID, requirement, pháp nhân, dữ liệu đầu vào, bước thực hiện, expected, actual, bằng chứng, người xác nhận và trạng thái**.

| Test ID | Requirement | Trường hợp | Bằng chứng cần có |
| --- | --- | --- | --- |
| **TC-CUR-01** | LOC-CUR-01 | Tạo đơn/hóa đơn USD ghi sổ VND | Chứng từ, tỷ giá, 100/10/110 USD và số VND theo ca thử |
| **TC-CUR-02** | LOC-CUR-02 | Thu đủ tiền tại tỷ giá khác | Bút toán, hết công nợ 110 USD và chênh 22.000 VND trong mô phỏng |
| **TC-CUR-03** | LOC-CUR-01 | Thiếu tỷ giá hoặc sai ngày | Cảnh báo/chặn/định tuyến theo yêu cầu đã chốt, không ghi số sai |
| **TC-TAX-01** | LOC-TAX-01 | Giá trước thuế, thuế mô phỏng 10% | Thuế 10 USD, tổng 110 USD, bút toán và báo cáo đối soát |
| **TC-TAX-02** | LOC-TAX-01 | Giá bao gồm thuế, nhiều dòng | Tách tiền và làm tròn theo bộ expected đã duyệt |
| **TC-TAX-03** | LOC-TAX-02 | Trả hàng hoặc điều chỉnh sau lập | Tham chiếu gốc, điều chỉnh số dư và báo cáo đúng |
| **TC-INV-01** | LOC-INV-01 | Tạo, duyệt, phát hành, nhận kết quả | ID, log, dữ liệu và trạng thái cuối đúng |
| **TC-INV-02** | LOC-INV-01 | Timeout và gửi lại cùng yêu cầu | Không tạo hai chứng từ có hiệu lực trái quy tắc; đối soát và phục hồi |
| **TC-INV-03** | LOC-INV-01 | Dịch vụ ngoài từ chối | Mã lỗi, owner xử lý, log, quyền sửa, phát lại an toàn |
| **TC-FRM-01** | LOC-FRM-01 | Mẫu theo pháp nhân và định dạng | Bản xuất khớp mẫu đã ký, số tiền không thay đổi |
| **TC-FRM-02** | LOC-FRM-01 | Nhiều dòng, nhiều trang, Unicode | Không cắt dòng/tổng, không mất dấu và đúng phân quyền |
| **TC-E2E-01** | Toàn nhóm LOC | Đơn → hóa đơn → công nợ → thu tiền → đối soát | ID xuyên hệ thống, số dư và trạng thái nhất quán |

**Điều kiện Fail cụ thể:** TC-INV-02 thất bại nếu thử timeout rồi phát lại khiến cùng giao dịch tạo hai chứng từ có hiệu lực trái thiết kế đã duyệt, ngay cả khi các yêu cầu API đều trả thành công.

### 10.1. Phủ ngoại lệ và tổ hợp có rủi ro

Nên bổ sung tổ hợp: hai pháp nhân với đồng tiền ghi sổ hoặc mẫu khác nhau; nhiều mã thuế trên cùng hóa đơn; ngày hiệu lực thay đổi; chiết khấu, trả hàng, thanh toán từng phần; tên khách dài; phát hành đồng thời; lỗi mạng và trạng thái phản hồi chậm.

Không nhất thiết thử mọi tổ hợp có thể có, nhưng phải chứng minh đã chọn ca theo **mức độ bắt buộc, tần suất, thiệt hại nếu sai và thay đổi kỹ thuật**. Phần chưa thử được ghi thành giả định/rủi ro có owner và lịch xử lý.

## 11. Cách đánh giá Pass, Fail và khoảng trống fit-gap

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Pass** | Đã đạt tiêu chí đã ký, có bằng chứng và được người có quyền xác nhận |
| **Partial** | Đạt một phần, phần thiếu được mô tả rõ với tác động |
| **Fail** | Đã thử theo điều kiện phù hợp và chứng minh không đạt |
| **Unverified** | Chưa đủ thử nghiệm hoặc bằng chứng để kết luận |
| **Blocked** | Chưa chạy được do thiếu môi trường, đầu vào hoặc bên phụ thuộc |

Không dùng **Unverified** làm Pass và không biến **Blocked** thành điểm tốt vì “chưa có lỗi”. Phiếu test cần lưu nền tảng, phiên bản, gói bản quyền, cấu hình, ID test, expected/actual, ảnh và log chứng từ, file đối soát, lỗi, ngày thử và tên người xác nhận.

### 11.1. Phân loại cách đáp ứng

| Cách đáp ứng | Cần kiểm chứng thêm |
| --- | --- |
| **Chức năng chuẩn** | Có trong phiên bản/gói được mua, hỗ trợ đúng biến thể và trường hợp ngoại lệ |
| **Cấu hình** | Tham số và quy tắc thiết lập được, có tài liệu và cách chuyển môi trường |
| **Phần mở rộng/tùy chỉnh** | Đặc tả, chi phí, bảo mật, kiểm thử, quyền bảo trì và tương thích nâng cấp |
| **Tích hợp** | Hợp đồng dữ liệu, đầu nguồn/đích, lỗi/retry, tài khoản, phí ngoài và vận hành |
| **Workaround** | Có được phép về nghiệp vụ/kiểm soát không; khối lượng, người làm, hạn chấm dứt |
| **Gap hoặc chưa chứng minh** | Bằng chứng thiếu, owner, kế hoạch POC lại và quyết định có thẩm quyền |

Một nền tảng có thể đáp ứng yêu cầu Must bằng phần mở rộng được cam kết **trước go-live**, nhưng phải chứng minh phương án khả thi và đưa hạng mục vào SOW, chi phí, lịch và tiêu chí nghiệm thu. Lời hứa “sẽ phát triển được” không đủ để đánh dấu Pass.

## 12. Đối chứng hai nền tảng theo điều kiện bắt buộc

**Ví dụ giả định:** Hội đồng đặt quy tắc rằng mọi yêu cầu Must phải có bằng chứng đạt trong phạm vi POC đã phê duyệt trước khi một giải pháp đi tiếp vào vòng so sánh TCO và rủi ro triển khai.

| Must | Nền tảng A | Nền tảng B |
| --- | --- | --- |
| LOC-CUR-01: giao dịch, ghi sổ đa tiền tệ | Pass | Pass |
| LOC-CUR-02: tất toán và chênh lệch tỷ giá | Pass | Pass |
| LOC-TAX-01: mã thuế và tính theo ma trận đã ký | Pass | Pass |
| LOC-TAX-02: điều chỉnh, tham chiếu và đối soát | Pass | Pass |
| LOC-INV-01: phát hành, trạng thái, retry không trùng | Pass | **Unverified**: chưa thử timeout |
| LOC-FRM-01: mẫu địa phương đã ký | Pass | Pass |
| **Gate tại thời điểm lab** | **Đủ bằng chứng 6/6 Must trong POC** | **Chưa đủ điều kiện vì thiếu bằng chứng 1 Must** |

B có thể có dashboard đẹp, nhiều ngôn ngữ hoặc thao tác nhanh hơn, nhưng những tính năng đó **không bù được** việc thiếu bằng chứng một điều kiện bắt buộc. Có thể đặt lịch thử lại TC-INV-02; khi có kết quả đúng và phê duyệt mới đổi trạng thái. Nếu thử xác nhận tạo trùng trái tiêu chí, chuyển thành Fail.

A mới đạt **phạm vi POC được định nghĩa**, chưa mặc nhiên sẵn sàng go-live. Quyết định cuối vẫn cần xét chi phí, đối tác, kiến trúc, license, hợp đồng, kiểm thử xuyên hệ thống, dữ liệu chuyển đổi và khả năng vận hành.

## 13. Đưa kết quả lab vào SOW, fit-gap và kế hoạch

| Gap | Tác động | Việc cần làm và đầu ra |
| --- | --- | --- |
| **GAP-CUR-01**: tỷ giá sai mốc | Sai công nợ và đối soát | Chốt nguồn/ngày tỷ giá, cấu hình và chạy lại TC-CUR-01/03 |
| **GAP-TAX-01**: làm tròn khác expected | Lệch thuế và báo cáo | Thuế/Kế toán chốt quy tắc, vendor cấu hình/sửa và kiểm chứng |
| **GAP-INV-01**: retry chưa an toàn | Có thể trùng chứng từ | POC lỗi mạng, trạng thái, idempotency và log đối soát |
| **GAP-FRM-01**: mẫu nhiều trang thiếu tổng | Chứng từ xuất không đạt mẫu | Sửa template, thử dữ liệu dài, duyệt lại bản mẫu |

Mỗi gap cần ID yêu cầu, mức ưu tiên, owner, phương án, hạn, phụ thuộc, chi phí, bằng chứng dự kiến và cấp quyết định. Những hạng mục **cấu hình, phần mở rộng, báo cáo, tích hợp** cần được ghi thành deliverable trong phạm vi đối tác với đầu ra và điều kiện nghiệm thu rõ. Nếu yêu cầu đã ký không đạt thì xử lý lỗi theo baseline; nếu doanh nghiệp bổ sung yêu cầu, chuyển qua **change request** và đánh giá lại giá, lịch, kiểm thử.

### Sơ đồ truy vết

~~~mermaid
flowchart TD
    A["Yêu cầu địa phương đã được xác nhận"] --> B["Ma trận tiền tệ, thuế, hóa đơn, biểu mẫu"]
    B --> C["Dữ liệu thử và kết quả kỳ vọng"]
    C --> D["Đối chứng nền tảng theo cùng kịch bản"]
    D --> E{"Đủ bằng chứng cho Must?"}
    E -->|Có| F["Fit-gap, phạm vi SOW và lựa chọn"]
    E -->|Chưa| G["POC bổ sung, xử lý gap hoặc loại"]
    G --> D
    F --> H["Cấu hình, tích hợp, migration"]
    H --> I["SIT/UAT, đối soát và nghiệm thu"]
    I --> J["Đánh giá go/no-go"]
    J --> K["Hypercare và vận hành"]
~~~

Chuỗi **requirement → test case → POC evidence → gap/decision → SOW → SIT/UAT → sign-off** giúp phân biệt lỗi cấu hình, giới hạn sản phẩm, thiếu hợp đồng bên thứ ba và thay đổi nghiệp vụ.

## 14. Vai trò, kiểm soát và trách nhiệm xác nhận

| Vai trò | Trách nhiệm |
| --- | --- |
| Finance/Tax owner địa phương | Xác nhận quy tắc tiền tệ, thuế, chứng từ và số liệu đối soát |
| Process owner E2E | Xác định kết quả của cả luồng và tiêu chí bàn giao giữa bộ phận |
| Legal/compliance khi cần | Xác minh căn cứ và hiệu lực của yêu cầu pháp lý |
| Data owner | Xác nhận mã dữ liệu, mapping, ID truy vết và quyền sử dụng dữ liệu |
| IT/solution architect | Kiểm tra tích hợp, môi trường, bản quyền, bảo mật và khả năng vận hành |
| Vendor/đối tác ERP | Chạy test, chứng minh cách đáp ứng, giải trình thiết kế và khắc phục phần thuộc phạm vi |
| QA/test lead | Chuẩn hóa kịch bản, đối chiếu expected/actual, quản lý bằng chứng và defect |
| PM/PMO và sponsor | Điều phối lịch, RAID, kiểm soát thay đổi, quyền phê duyệt và quyết định lựa chọn |

Người chạy test **không tự động có quyền chấp nhận kết quả nghiệp vụ**. Ví dụ IT có thể xác nhận cơ chế chống trùng kỹ thuật nhưng không tự phê duyệt thuế suất, số dư kế toán hoặc ngoại lệ hóa đơn thuộc quyền người khác.

## 15. Kết nối lab với SIT/UAT, cutover và hypercare

**SIT:** Chạy giao dịch qua ERP, dịch vụ hóa đơn, ngân hàng và hệ thống liên quan với cùng ID; thử cả kết nối bình thường, mất phản hồi, retry và đối soát. Nếu môi trường bên thứ ba chưa sẵn sàng, ghi dependency và giới hạn bằng chứng.

**UAT:** Key user, Kế toán/Thuế và process owner kiểm tra chứng từ, hạch toán, phân quyền, mẫu đã ký, lỗi và xử lý ngoại lệ. Mỗi nhóm ký phần thuộc quyền, không lấy kết quả kiểm thử đơn lẻ thay xác nhận toàn quy trình.

**Di chuyển dữ liệu:** Kiểm tra công nợ theo đồng tiền gốc và ghi sổ, số dư, mã thuế, trạng thái chứng từ chưa hoàn tất, ID gốc và lịch sử điều chỉnh. Không chuyển một tổng số dư rồi bỏ mất thông tin ngoại tệ cần thiết cho tất toán.

**Cutover:** Xác nhận tỷ giá/hiệu lực, cấu hình mã thuế, mẫu hóa đơn đang dùng, chuỗi số theo quy tắc, chứng thư/tài khoản dịch vụ, quyền, giám sát, rollback và người quyết định go/no-go. Tránh hai hệ thống cùng phát hành cùng loại chứng từ vượt ngoài kịch bản chuyển đổi đã duyệt.

**Hypercare:** Theo dõi tỷ lệ hóa đơn bị từ chối, tồn đọng trạng thái, lỗi quy đổi tiền, mã thuế sai, báo cáo lệch và biểu mẫu chưa đúng. Bàn giao runbook, lịch rà soát thay đổi chính sách, owner và SLA xử lý.

**POC đạt không thay thế nghiệm thu triển khai.** Bằng chứng lựa chọn nền tảng cần được tái kiểm tra trên cấu hình thực tế, dữ liệu đại diện, quyền người dùng và hệ thống tích hợp thực.

## 16. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra đồng tiền có trong danh mục | Không biết tỷ giá, chênh lệch và sổ có đúng | Thử đến tất toán và báo cáo |
| Dùng một mã thuế cho mọi ca | Bỏ sót phân loại, ngoại lệ và thay đổi hiệu lực | Ma trận điều kiện đã xác nhận, thử theo từng loại |
| Coi in PDF là phát hành hóa đơn đầy đủ | Thiếu trạng thái, dịch vụ, lỗi, xác thực và lưu trữ | Thử vòng đời chứng từ và hệ thống ngoài |
| Chỉ nhìn một mẫu một trang | Lỗi nhiều dòng, dấu, tổng và pháp nhân | Bộ dữ liệu biên và so sánh mẫu đã ký |
| Nhập kiểu số địa phương vào trường API máy đọc | Sai số hoặc lỗi parse | Tách format hiển thị và hợp đồng dữ liệu |
| Để vendor tùy chọn dữ liệu demo | Kết quả không thể so sánh | Cố định input và expected |
| Chấm Pass khi chưa thử lỗi/retry | Có thể nhân đôi hóa đơn sau go-live | Ghi Unverified, thử POC bổ sung |
| Quên gói license và phiên bản | Mua xong không có tính năng đã demo | Ghi rõ phiên bản, module, phí và cách triển khai |
| Không kiểm tra căn cứ pháp lý hiệu lực | Quy tắc cũ hoặc không đúng phạm vi | Owner chuyên môn xác minh nguồn, ngày và loại giao dịch |
| Đẩy Must sang giai đoạn sau để tăng điểm vendor | Điều kiện vận hành bắt buộc bị bỏ qua | Dùng gate, ngoại lệ phải phê duyệt |
| Không truy vết tới SOW và nghiệm thu | Chọn đúng nhưng đối tác không cam kết bàn giao | Requirement → SOW → test → sign-off |

## 17. Bài tập thực hành độc lập và tự đối chiếu

**Bối cảnh giả định:** Một pháp nhân ghi sổ bằng VND, bán hàng bằng USD. Nhóm tài chính đã phê duyệt riêng cho bài tập tỷ giá khi ghi nhận **24.000 VND/USD**, tỷ giá khi thu tiền **24.300 VND/USD**, mức thuế mô phỏng **10% trên giá chưa thuế**, làm tròn VND đến số nguyên. Những giá trị này không phải quy định/tỷ giá hiện hành.

Hóa đơn thử **INV-EX-17** có **3 sản phẩm**, đơn giá trước thuế **40 USD**, không có chiết khấu/phí. Khách thanh toán đủ bằng USD. Nền tảng A tính số và bút toán đúng, nhưng khi thử timeout có dấu hiệu phát hành trùng; nền tảng B chống trùng tốt nhưng chưa chứng minh được báo cáo thuế sau điều chỉnh.

**Yêu cầu thực hành:**

1. Tính giá trước thuế, thuế, tổng bằng USD và số quy đổi VND tại ngày hóa đơn.
2. Tính số VND tương đương khi thu đủ tiền tại tỷ giá mới và chênh lệch theo mô hình thử.
3. Viết một test tiền tệ, một test thuế và một test hóa đơn retry kèm bằng chứng.
4. Phân loại điểm chưa chứng minh của A/B và điều kiện phải kiểm thử tiếp.
5. Đề xuất chủ thể duyệt nghiệp vụ thuế, chủ thể duyệt kỹ thuật chống trùng và hai điều kiện nghiệm thu.

### Tự đối chiếu phép tính

\[
\text{Giá trước thuế}=3\times40=120\ \text{USD}
\]

\[
\text{Thuế mô phỏng}=120\times10\%=12\ \text{USD}
\]

\[
\text{Tổng}=120+12=132\ \text{USD}
\]

| Chỉ tiêu | USD | VND tại 24.000 |
| --- | ---: | ---: |
| Giá trước thuế | 120 | 2.880.000 |
| Thuế mô phỏng | 12 | 288.000 |
| **Tổng** | **132** | **3.168.000** |

Khi thu đủ 132 USD tại **24.300 VND/USD**, số quy đổi bằng **3.207.600 VND**. Chênh lệch theo mô hình thử là \(3.207.600-3.168.000=\mathbf{39.600\ VND}\). Công nợ ngoại tệ **132 USD** phải về **0 USD** sau đối soát.

| ID | Ca thử | Expected và bằng chứng |
| --- | --- | --- |
| **EX-CUR-01** | Thu ở tỷ giá khác | Công nợ đóng, bút toán chênh 39.600 VND theo ca, log và đối soát |
| **EX-TAX-01** | Thuế mô phỏng trên 120 USD | Thuế 12 USD/288.000 VND, tổng 132 USD; chứng từ và báo cáo khớp |
| **EX-INV-01** | Timeout và retry cùng invoice ID | Một chứng từ có hiệu lực theo mô hình thử, tra cứu trạng thái và log đầy đủ |

Với A, nếu **đã xác nhận phát hành trùng trái tiêu chí**, EX-INV-01 là **Fail**; nếu chỉ nghi ngờ mà chưa tái hiện, đánh dấu **Unverified** và thử lại. Với B, phần báo cáo sau điều chỉnh là **Unverified** cho đến khi có test và đối soát; chưa đủ căn cứ để khẳng định Fail. Nếu những yêu cầu đó là Must, **chưa giải pháp nào được xác nhận đủ gate chỉ từ dữ kiện bài tập**.

Owner Thuế/Kế toán phê duyệt công thức và chứng từ theo chính sách có hiệu lực; IT/kiến trúc cùng đối tác xác nhận kỹ thuật retry; process owner và QA kiểm tra toàn luồng. Điều kiện nghiệm thu: **các ca bắt buộc có bằng chứng đạt** và **đối soát được dữ liệu giữa hóa đơn, sổ, dịch vụ phát hành và báo cáo**, với lỗi trọng yếu đã xử lý theo quyền phê duyệt.

## 18. Checklist kết thúc lab và đối chứng

- [ ] Có requirement ID, pháp nhân, địa bàn, loại giao dịch, ngày hiệu lực và người xác nhận.
- [ ] Căn cứ pháp lý/chính sách đã được kiểm tra; giả định chưa rõ được ghi riêng.
- [ ] Cùng bộ dữ liệu, bước và expected output cho mọi nền tảng.
- [ ] Đã ghi đúng phiên bản, license, module và thành phần tích hợp dùng trong POC.
- [ ] Đã kiểm chứng đồng tiền giao dịch/ghi sổ, tỷ giá, ngày áp dụng, làm tròn và chênh lệch khi tất toán.
- [ ] Đã kiểm chứng mã thuế, giá trước/sau thuế, ngoại lệ, điều chỉnh và báo cáo.
- [ ] Đã kiểm chứng vòng đời hóa đơn, trạng thái cuối, timeout, retry, chống trùng và lưu trữ.
- [ ] Đã kiểm chứng biểu mẫu theo pháp nhân, ngày/số, Unicode, nhiều trang, quyền xuất và số liệu.
- [ ] Đã kiểm tra kết quả xuyên luồng giao dịch, bút toán, tích hợp, công nợ và đối soát.
- [ ] Mỗi test có expected/actual, log/bằng chứng, ngày chạy và người ký xác nhận.
- [ ] Phân biệt Pass, Fail, Partial, Unverified và Blocked; thiếu bằng chứng không thành Pass.
- [ ] Mỗi Must chưa đạt có gap, phương án, owner, hạn và cấp quyết định.
- [ ] Đầu ra cấu hình, tùy chỉnh, báo cáo, tích hợp có liên kết fit-gap/SOW/chi phí/tiêu chí nghiệm thu.
- [ ] Kết quả được liên kết tới SIT/UAT, di chuyển dữ liệu, cutover và hypercare.
- [ ] Có cơ chế cập nhật khi yêu cầu, chính sách, pháp luật hoặc phiên bản nền tảng thay đổi.

**Kết quả cần đạt:** Lab bản địa hóa phải giúp doanh nghiệp biết **yêu cầu nào đã được xác nhận, nền tảng nào chứng minh được bằng dữ liệu thử, phần nào còn phụ thuộc cấu hình/tùy chỉnh/tích hợp và rủi ro nào chưa được xử lý**. Kiểm chứng tiền tệ, thuế, hóa đơn và biểu mẫu theo từng pháp nhân sẽ tạo bằng chứng đáng tin cậy cho lựa chọn giải pháp, thiết kế triển khai, đối soát, nghiệm thu và chuyển đổi ERP.
