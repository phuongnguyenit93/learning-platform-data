# Phân tích chênh lệch do mapping, làm tròn, tỷ giá hoặc thời điểm chốt

## 1. Mục tiêu và bối cảnh

Trong dự án ERP, di chuyển dữ liệu không kết thúc khi công cụ báo “load thành công” hoặc khi tổng số dư hai hệ thống bằng nhau. Đội triển khai phải chứng minh dữ liệu đích phản ánh đúng từng đối tượng, đúng tài khoản, đúng số lượng, đúng giá trị và đúng thời điểm chốt. Một sai lệch có thể đến từ mapping sai, quy tắc làm tròn khác nhau, tỷ giá/loại tỷ giá không thống nhất hoặc giao dịch nằm khác phía của thời điểm cutoff. Nếu không phân loại đúng nguyên nhân, nhóm dự án có thể sửa nhầm dữ liệu, bù trừ sai lệch giữa các đối tượng hoặc nạp lặp dữ liệu.

Bài học này hướng dẫn phân tích chênh lệch khi migration và reconciliation giữa hệ thống nguồn, hệ thống đích, sổ phụ và sổ cái. Trọng tâm là thiết lập baseline, đối chiếu tổng và chi tiết, phân loại nguyên nhân, giữ dấu vết, sửa mapping và chạy lại có kiểm soát, xử lý giao dịch sau cutoff, rồi quyết định tiếp tục hay hoãn chuyển đổi.

Tình huống thực hành CD-09 được dùng làm ca chính. Công ty CT09 sử dụng VND, chốt nguồn lúc 20:00 ngày 30/09/2026. Lượt R1 có hai khoản phải thu bị hoán đổi đối tác dù số dòng, tổng công nợ và tổng Nợ/Có vẫn cân. Tình huống cho thấy đối chiếu tổng là cần thiết nhưng chưa đủ: phải đối chiếu theo khóa nguồn, đối tác, chứng từ, hạn thanh toán và tài khoản.

Sau bài học, người học có thể:

- Thiết lập phạm vi, cutoff và snapshot nguồn có thể truy vết.
- Phân biệt sai lệch mapping, rounding, FX và timing.
- Đối chiếu số lượng, giá trị, đối tượng, tài khoản và sổ cái.
- Phát hiện trường hợp tổng khớp nhưng chi tiết sai.
- Phân tích chênh lệch theo quy ước target minus source.
- Xử lý tài sản theo nguyên giá, hao mòn và giá trị còn lại mà không ghi trùng.
- Sửa mapping, reset/đảo hợp lệ và chạy lại R2 không nạp chồng.
- Tách nhánh từ chối dữ liệu khỏi ca migration chính.
- Xử lý giao dịch phát sinh sau cutoff và giao dịch offline.
- Tính mốc rollback, xác định GO/NO-GO và chuẩn bị bằng chứng sign-off.

## 2. Phạm vi và bộ số liệu CD-09

Công ty CT09 dùng VND. Thời điểm chốt dữ liệu nguồn là **20:00 ngày 30/09/2026, giờ Việt Nam**. Đích là môi trường thử có thể đặt lại. Các giá trị trong bảng tính bằng **triệu đồng**, trừ khi ghi rõ đơn vị khác.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
| --- | --- | --- | ---: | --- |
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Bảng cân đối thử nguồn có:

- Bên Nợ: phải thu 130, tồn kho 60, nguyên giá tài sản 120 và tiền gửi 40.
- Bên Có: hao mòn lũy kế 30, phải trả 70 và vốn 250.
- Tổng Nợ = 130 + 60 + 120 + 40 = **350 triệu**.
- Tổng Có = 30 + 70 + 250 = **350 triệu**.

Dòng FA-01 có giá trị còn lại 90 triệu vì 120 triệu nguyên giá trừ 30 triệu hao mòn. Số 90 là giá trị ròng của tài sản trong sổ phụ; không cộng thêm 90 vào sổ cái khi sổ cái đã có nguyên giá 120 bên Nợ và hao mòn 30 bên Có. Nếu nạp các khoản mở đã tự tạo số dư tài khoản đối chiếu thì không nạp thêm số dư tổng tương ứng lần nữa.

## 3. Bốn nhóm nguyên nhân chênh lệch

| Nhóm | Dấu hiệu thường gặp | Câu hỏi xác minh |
| --- | --- | --- |
| Mapping | Sai đối tác, tài khoản, plant, kho, cost center, currency hoặc object | Khóa nguồn đã được chuyển tới đúng khóa đích chưa? |
| Rounding | Chênh lệch nhỏ ở đơn giá, dòng, chứng từ hoặc tổng | Hai hệ thống làm tròn ở cùng cấp và cùng độ chính xác chưa? |
| FX | Giá trị nội tệ khác dù số ngoại tệ giống nhau | Có cùng currency, rate type, rate date, nguồn tỷ giá và chiều quy đổi không? |
| Cutoff/timing | Giao dịch chỉ xuất hiện ở một phía hoặc khác kỳ | Giao dịch phát sinh/commit trước hay sau thời điểm chốt? |

Một chênh lệch có thể có nhiều nguyên nhân, nhưng phải phân loại theo từng dòng hoặc từng nhóm giao dịch. Không dùng “rounding” hay “FX” làm nhãn chung để che một mapping sai. Trong CD-09, CT09 dùng VND và không cung cấp tỷ giá ngoại tệ hay số chênh lệch rounding cụ thể; do đó các mục rounding và FX trong bài này là phương pháp chẩn đoán tổng quát, không phát sinh số liệu giả định cho ca chính.

## 4. Nguyên tắc đối chiếu và quy ước dấu

### 4.1. Đối chiếu từ tổng đến chi tiết

Thực hiện theo các lớp:

1. Phạm vi pháp nhân, kỳ, currency, cutoff và trạng thái snapshot.
2. Số lượng bản ghi theo loại đối tượng.
3. Tổng giá trị theo loại, tài khoản và currency.
4. Chi tiết theo khóa nguồn, đối tác, chứng từ và object đích.
5. Số dư sổ phụ với tài khoản đối chiếu trong GL.
6. Tình trạng giao dịch, hạn thanh toán, số lượng và đơn vị tính.
7. Giao dịch phát sinh sau cutoff và các ngoại lệ.

Tổng khớp không chứng minh từng dòng đúng. Phải có đối chiếu chi tiết cho các đối tượng trọng yếu.

### 4.2. Quy ước dấu

Trong bài học, dùng:

`Delta = Giá trị đích - Giá trị nguồn kỳ vọng`

- Delta âm: giá trị tại đích thấp hơn nguồn kỳ vọng.
- Delta dương: giá trị tại đích cao hơn nguồn kỳ vọng.
- Delta bằng 0: tổng giá trị của chiều đang xét bằng nhau; vẫn phải kiểm tra khóa và chi tiết.

Khi tổng hợp theo đối tác, phải so sánh cùng chiều và cùng phạm vi. Không bù một delta âm của BP-A với delta dương của BP-B để kết luận hai khoản phải thu đúng.

### 4.3. Ngưỡng sai lệch

Với CD-09, không cho phép sai lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài thử. Ngưỡng zero tolerance này áp dụng cho các khoản mở đang đối chiếu; không được tự đặt ngưỡng tiền hoặc tỷ lệ phần trăm để chấp nhận sai mapping.

Với rounding/FX ở dự án khác, ngưỡng phải do Finance phê duyệt theo currency, loại dữ liệu, chính sách kế toán và quy định áp dụng. Phần dư chỉ được ghi vào tài khoản rounding/FX khi có rule, owner và approval; không tự điều chỉnh để ép tổng khớp.

## 5. Chốt phạm vi và snapshot nguồn

### 5.1. Xác nhận cutoff

Trước khi trích xuất:

- Ghi ngày, giờ, múi giờ và kỳ kế toán.
- Xác định giao dịch nào được tính vào snapshot.
- Dừng hoặc kiểm soát nhập liệu, interface, batch và job theo kế hoạch.
- Ghi nhận giao dịch đang xử lý, chưa commit hoặc đang nằm trong queue.
- Chốt người xác nhận nguồn và người kiểm tra.
- Lưu query/report, thời điểm trích xuất, số dòng, tổng số dư và mã snapshot.
- Xác nhận bản backup/restore có thể dùng cho môi trường thử.

Với CD-09, snapshot nguồn là **20:00 ngày 30/09/2026**. Không đưa giao dịch phát sinh sau thời điểm này vào baseline chỉ vì nó xuất hiện trước lúc migration kết thúc.

### 5.2. Khóa giao dịch và giao diện

Từ 20:00 đến 20:30, diễn tập yêu cầu khóa giao dịch, dừng tác vụ và interface, chụp số dư nguồn và xác nhận bản phục hồi. Ghi lại các giao dịch bị giữ lại để xử lý sau khi mở hệ thống. Nếu có giao dịch tiếp tục phát sinh, phải xác định chúng thuộc snapshot hay danh sách pending/post-cutoff.

### 5.3. Snapshot phải có thể tái lập

Lưu tối thiểu:

- Mã lần chạy/snapshot.
- Ngày giờ và múi giờ.
- Phạm vi company, plant, ledger, account và object.
- Trạng thái kỳ và cutoff.
- Số dòng, số lượng, tổng giá trị và currency.
- Báo cáo nguồn và người xác nhận.
- Hash/export reference nếu quy trình có sử dụng.
- Danh sách giao dịch đang xử lý hoặc loại trừ.

## 6. Mapping và khóa định danh

Mapping là nguyên nhân chính của lỗi CD-09. Mỗi bản ghi phải giữ được quan hệ từ khóa nguồn tới khóa đích.

### 6.1. Không dùng khóa rút gọn thiếu phạm vi

Một mã khách hàng như A-09 hoặc B-09 có thể có phần số cuối giống nhau. Nếu chuẩn hóa sai và chỉ giữ “09”, hai khách hàng sẽ bị nhập thành cùng một khóa. Khóa mapping phải chứa đủ namespace/phạm vi cần thiết, ví dụ source system, company, partner/customer domain và mã nguồn gốc.

### 6.2. Mapping register

| Trường | Ý nghĩa |
| --- | --- |
| Source system | Hệ thống phát sinh dữ liệu |
| Source key | Khóa duy nhất tại nguồn |
| Source object | Loại đối tượng/chứng từ |
| Target key | Khóa đích đã xác nhận |
| Target object | Loại đối tượng đích |
| Effective date | Ngày hiệu lực |
| Rule/version | Phiên bản quy tắc mapping |
| Owner/approver | Người lập và người duyệt |
| Validation status | Đạt, lỗi, chờ xác minh |
| Evidence | Bảng mapping, test và approval |

### 6.3. Kiểm tra mapping

- Đúng một nguồn tới đúng đối tượng đích theo rule.
- Không có khóa đích ngoài phạm vi hoặc không tồn tại.
- Không có hai source key khác nhau bị gộp trái phép.
- Không mất leading zero hoặc ký tự phân biệt.
- Đúng quan hệ company/partner/account/plant/storage location.
- Mapping có hiệu lực tại ngày chốt.
- Kiểm tra duplicate và orphan trước khi load.
- Đối chiếu sau load theo cả source key và target key.

## 7. Phân tích lỗi R1 trong CD-09

Ở lượt R1, bước chuẩn hóa rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng mapping được sửa tay nhưng ghép nhầm AR-01 sang BP-B và AR-02 sang BP-A.

| Khóa nguồn | Đối tác đúng | Giá trị nguồn | Đối tác R1 | Giá trị R1 |
| --- | --- | ---: | --- | ---: |
| AR-01 | BP-A | 80 | BP-B | 80 |
| AR-02 | BP-B | 50 | BP-A | 50 |
| **Tổng** | | **130** | | **130** |

Nếu chỉ kiểm tra số dòng và tổng AR, R1 có vẻ đúng: vẫn có hai khoản phải thu, tổng vẫn là 130 triệu. Nhưng chi tiết theo đối tác sai:

| Đối tác | Nguồn kỳ vọng | R1 | Delta (đích - nguồn) |
| --- | ---: | ---: | ---: |
| BP-A | 80 | 50 | **-30** |
| BP-B | 50 | 80 | **+30** |
| **Tổng** | **130** | **130** | **0** |

Đây là lỗi mapping, không phải rounding hoặc FX. Delta tổng bằng 0 vì hai khoản bị hoán đổi có cùng tổng; nó không làm cho sai lệch theo từng đối tác biến mất.

### 7.1. Hạn thanh toán xác nhận lỗi nghiệp vụ

- AR-01 thuộc khách A-09, hạn 25/09/2026, đã quá hạn tại thời điểm chốt 30/09.
- AR-02 thuộc khách B-09, hạn 12/10/2026, chưa đến hạn tại thời điểm chốt.

Khi hoán đổi BP-A và BP-B, không chỉ số dư đối tác sai mà cả tuổi nợ/trạng thái quá hạn cũng bị gắn nhầm khách. Phải kiểm tra partner, chứng từ, due date và trạng thái cùng lúc.

### 7.2. Vì sao GL vẫn cân

R1 hoán đổi hai khoản phải thu nhưng không làm thay đổi tổng AR 130 triệu. Vì vậy tổng Nợ/Có vẫn có thể bằng nhau. Cân bằng GL là điều kiện cần; đối chiếu sổ phụ theo đối tác và từng khoản mở là điều kiện bổ sung bắt buộc.

## 8. Đối chiếu số dư và sổ cái

### 8.1. Bảng kiểm soát số dư CD-09

| Khoản mục | Nguồn | Kiểm tra tại đích |
| --- | ---: | --- |
| Phải thu AR-01 + AR-02 | 130 | Hai khoản đúng BP-A/BP-B, đúng due date |
| Phải trả AP-01 | 70 | BP-C, chưa thanh toán |
| Tồn kho ST-01 | 60 | PL1/K01/M01/L01, 100 chiếc |
| Tài sản FA-01 | 90 net | TS-01; nguyên giá 120, hao mòn 30 |
| Tiền gửi BK-01 | 40 | NH-01, khớp sao kê |
| Tổng Nợ GL | 350 | Khớp số dư nguồn theo cùng phạm vi |
| Tổng Có GL | 350 | Khớp số dư nguồn theo cùng phạm vi |

### 8.2. Tài sản cố định

Phải phân biệt ba giá trị:

- Nguyên giá: 120 triệu.
- Hao mòn lũy kế: 30 triệu.
- Giá trị còn lại: 90 triệu.

Sổ phụ tài sản có thể thể hiện giá trị còn lại 90 triệu, trong khi GL giữ nguyên giá và tài khoản hao mòn riêng. Không ghi thêm 90 triệu vào GL bên Nợ nếu 120 triệu nguyên giá và 30 triệu hao mòn đã được nạp. Đối chiếu cả asset ID TS-01, nguyên giá, ngày hiệu lực, hao mòn và giá trị còn lại.

### 8.3. Không nạp trùng số dư kiểm soát

Nếu migration các khoản mở AR/AP tự tạo số dư tài khoản đối chiếu, không nạp thêm một journal tổng AR/AP lần nữa. Nếu phương án chuyển đổi nạp GL opening balances riêng, phải xác định rõ cơ chế loại trừ/tài khoản clearing để không nhân đôi. Mỗi loại số dư phải có một đường ghi nhận được phê duyệt.

## 9. Phân tích sai lệch do làm tròn

CD-09 không cung cấp một chênh lệch rounding định lượng. Khi gặp sai lệch làm tròn trong dự án khác, hãy kiểm tra cách tính trước khi ghi nhận điều chỉnh.

### 9.1. Các điểm thường khác nhau

- Làm tròn theo đơn giá, từng dòng, từng chứng từ hay tổng kỳ.
- Số chữ số thập phân của đơn giá và tỷ lệ.
- Độ chính xác lưu trữ nội bộ và độ chính xác hiển thị.
- Quy tắc half-up, half-even hoặc quy tắc do hệ thống quy định.
- Quy đổi đơn vị đo trước hay sau khi làm tròn.
- Cách phân bổ phần dư giữa các dòng.
- Currency decimal và rounding rule theo loại tiền.

### 9.2. Cách kiểm tra

1. Lấy cùng bộ dữ liệu nguồn và cùng precision.
2. Tính lại ở cấp dòng theo rule nguồn.
3. Tính lại ở cấp dòng theo rule đích.
4. So sánh tổng các dòng đã làm tròn với tổng tính từ giá trị chưa làm tròn.
5. Kiểm tra unit conversion và quantity precision.
6. Xác định phần dư có được phép ghi vào rounding account hay phải phân bổ theo rule.
7. Lưu công thức, precision, rule version và người phê duyệt.

Ví dụ công thức phân tích:

`Delta rounding = Tổng giá trị đích đã làm tròn - Tổng giá trị nguồn theo quy tắc đối chiếu`

Không cộng bù sai lệch giữa các đối tác, tài khoản hoặc pháp nhân. Nếu một dòng sai khóa hoặc sai số lượng, đó không phải rounding difference.

## 10. Phân tích sai lệch do tỷ giá

CT09 dùng VND và phụ lục không cung cấp giao dịch ngoại tệ hoặc tỷ giá, nên không tính một delta FX cho CD-09. Với dữ liệu đa tiền tệ ở dự án khác, kiểm tra từng thành phần sau.

### 10.1. Các yếu tố tỷ giá

- Transaction/document currency.
- Local/company code currency.
- Group/reporting currency nếu có.
- Rate type (ví dụ tỷ giá giao dịch hay tỷ giá phục vụ báo cáo).
- Rate date: ngày chứng từ, ngày hạch toán hoặc ngày chốt theo policy.
- Nguồn tỷ giá và phiên bản bảng tỷ giá.
- Chiều quy đổi và đơn vị yết giá.
- Số chữ số precision của rate.
- Quy tắc xử lý chênh lệch tỷ giá thực hiện/chưa thực hiện.

### 10.2. Quy trình phân tích

1. Đối chiếu số tiền ngoại tệ gốc trước.
2. Xác nhận cùng currency code và đơn vị yết giá.
3. Kiểm tra rate type, rate date và nguồn tỷ giá.
4. Tính lại số nội tệ theo đúng rule của từng hệ thống.
5. Tách chênh lệch do rate khỏi chênh lệch do rounding.
6. Xác định account/ledger nhận FX difference theo policy.
7. Lưu tỷ giá, ngày, nguồn và approval.

Không dùng tỷ giá cuối kỳ thay cho tỷ giá giao dịch nếu policy yêu cầu tỷ giá ngày chứng từ. Không gọi một sai lệch mapping khách hàng là FX difference chỉ vì tổng nội tệ khác nhau.

## 11. Phân tích sai lệch do thời điểm chốt

Timing difference xảy ra khi nguồn và đích lấy dữ liệu ở thời điểm khác nhau hoặc giao dịch đang ở trạng thái chưa hoàn tất tại cutoff.

### 11.1. Phân loại giao dịch theo thời điểm

- Đã commit trước cutoff: thuộc snapshot nếu nằm trong scope.
- Tạo trước cutoff nhưng commit sau: phải xử lý theo policy trạng thái và cutoff.
- Phát sinh sau cutoff: không đưa vào snapshot nguồn đã chốt.
- Đang ở queue/interface: ghi vào danh sách pending, không tự coi là đã ghi sổ.
- Giao dịch offline: ghi riêng, nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch.

### 11.2. CD-09 cutoff

- Snapshot nguồn: 20:00 ngày 30/09/2026.
- Từ 20:00–20:30: khóa giao dịch, dừng tác vụ/interface, chụp số dư và xác nhận bản phục hồi.
- OFF-09 phát sinh lúc 21:55, sau cutoff; không cộng vào snapshot 20:00.
- Sau khi hệ thống được chọn mở giao dịch, nhập OFF-09 đúng một lần trên hệ thống đó và theo dõi trong danh sách giao dịch sau cutoff.

Không đưa giao dịch sau cutoff vào số dư nguồn để làm cho đích khớp. Cần một danh sách cutover/post-cutoff riêng, có owner và trạng thái xử lý.

### 11.3. Kiểm tra hạn thanh toán theo ngày chốt

Due date phải được đánh giá tại cùng ngày cutoff. Với CD-09, AR-01 quá hạn vì hạn 25/09, còn AR-02 chưa đến hạn vì hạn 12/10. Không lấy ngày chạy báo cáo sau migration để thay đổi trạng thái quá hạn tại thời điểm snapshot.

## 12. Thứ tự tải và đối chiếu đối tượng

Thứ tự tải phụ thuộc vào quan hệ dữ liệu và công cụ của phương án đã chọn. Với CD-09, cần đảm bảo đối tượng đối tác BP-A/B/C đã hợp lệ trước khi nạp khoản mở AR/AP tham chiếu tới chúng.

Thứ tự logic cần xác nhận trong kế hoạch thử:

1. Cấu trúc tổ chức và tài khoản.
2. Master data đối tác/khách hàng/nhà cung cấp.
3. Các đối tượng nền và mapping đã được duyệt.
4. Số dư và khoản mở theo dependency.
5. Tồn kho theo plant/kho/vị trí.
6. Tài sản theo asset ID và cấu trúc nguyên giá/hao mòn.
7. Tiền gửi và số dư ngân hàng đã đối chiếu.
8. Đối chiếu sổ phụ với GL và kiểm tra báo cáo.

Đây là thứ tự logic tham chiếu; thứ tự thực thi cụ thể phải tuân theo dependency và công cụ của phương án migration được phê duyệt.

## 13. Quản lý hai phương án migration và nhật ký

CD-09 yêu cầu hai phương án migration có công cụ và nhật ký riêng. Điều này có nghĩa mỗi phương án phải có dấu vết độc lập về input, mapping version, run ID, output, error, reconciliation và người thực hiện.

- Không trộn log của hai phương án để tạo một kết quả không truy vết được.
- Không dùng kết quả của một phương án làm bằng chứng cho phương án kia nếu chưa có bước đối chiếu được duyệt.
- Nếu đổi phương án, phải ghi rõ điểm chuyển, snapshot và trạng thái dữ liệu.
- Không nạp lại bằng Migration Cockpit vào chính hệ thống vừa chuyển đổi.
- Không chạy song song hai phương án lên cùng một tập dữ liệu đích nếu chưa có cơ chế cô lập và reset được phê duyệt.

Không tự đặt tên hoặc suy đoán công cụ của hai phương án khi hồ sơ dự án chưa nêu. Hãy ghi đúng tên công cụ thực tế trong runbook và bảo đảm mỗi công cụ có log riêng.

## 14. Phân tích R1 và bảo toàn bằng chứng

Khi phát hiện R1 hoán đổi AR-01 và AR-02:

1. Dừng các bước phụ thuộc vào kết quả R1.
2. Giữ nguyên log, input, mapping version và output R1.
3. Đánh dấu chính xác hai dòng sai, không xóa dấu vết.
4. Ghi mapping đúng: AR-01 → BP-A; AR-02 → BP-B.
5. Đối chiếu customer, due date và account.
6. Xác định cách reset hoặc đảo hợp lệ trong môi trường thử.
7. Xác nhận môi trường đã trở về trạng thái trước R1.
8. Chỉ sau đó mới nạp R2 từ cùng bộ đầu vào đã kiểm soát.

Không sửa trực tiếp dữ liệu đã nạp để làm cho báo cáo khớp mà không có log/approval. Không nạp thêm hai khoản mới chồng lên hai khoản R1.

## 15. Chạy R2 và tiêu chí đối chiếu lại

R2 là lượt chạy lại sau khi sửa mapping và đặt lại/đảo hợp lệ trạng thái R1 trong môi trường thử.

### 15.1. Điều kiện trước R2

- Mapping version đã sửa và được kiểm tra độc lập.
- BP-A và BP-B tồn tại, đúng trạng thái và đúng phạm vi.
- R1 đã được bảo toàn bằng chứng và reset/đảo hợp lệ.
- Không còn hai khoản R1 đang hoạt động song song.
- Input và cutoff giống bộ nguồn đã chốt.
- Run ID mới và log R2 được tách khỏi R1.
- Người thực hiện và người kiểm tra được chỉ định.

### 15.2. Kết quả mong đợi

| Khóa nguồn | Khóa đích đúng | Giá trị | Kết quả R2 |
| --- | --- | ---: | --- |
| AR-01 | BP-A | 80 | Đúng một khoản |
| AR-02 | BP-B | 50 | Đúng một khoản |
| **Tổng** | | **130** | **Hai khoản, không trùng** |

Sau R2:

- Delta BP-A = 0.
- Delta BP-B = 0.
- Tổng AR = 130 triệu.
- Due date và trạng thái quá hạn khớp nguồn.
- Không có orphan hoặc duplicate.
- GL và sổ phụ đối chiếu được.

Chạy lại cùng input R2 phải giữ đúng một dòng cho từng source key. Nếu hệ thống không tự idempotent, phải reset hoặc đảo đúng quy trình trước khi chạy lại; không nạp chồng.

## 16. Nhánh thử riêng: BP-B thiếu trường bắt buộc

Phụ lục yêu cầu một nhánh thử độc lập: bỏ trường bắt buộc của BP-B để kiểm tra đối tượng bị từ chối và thứ tự tải lại.

Nhánh này không được cộng vào kết quả R2 chính.

Các bước:

1. Tạo môi trường/bộ dữ liệu thử riêng có thể đặt lại.
2. Giữ nguyên bằng chứng input và cố ý bỏ trường bắt buộc của BP-B.
3. Chạy validation/load theo phương án đã chọn.
4. Xác nhận BP-B hoặc đối tượng phụ thuộc bị reject với reason code rõ.
5. Xác nhận AR-02 không được tạo thành khoản phải thu mồ côi.
6. Lưu reject log, run ID và trạng thái các object liên quan.
7. Bổ sung trường đúng, kiểm tra BP-B trước.
8. Tải lại theo thứ tự dependency được duyệt.
9. Đối chiếu AR-02, BP-B và GL sau khi hoàn tất.

Không bỏ qua lỗi master data bằng cách map AR-02 sang BP-A hoặc một đối tác tạm không được duyệt.

## 17. Giao dịch thu thử 20 triệu sau R2

Trong bản sao sau R2, thử thu 20 triệu cho AR-01 để xác minh quan hệ giữa khoản phải thu và tiền gửi. Đây là giao dịch thử sau migration, không thuộc snapshot nguồn 20:00.

Trạng thái trước thu:

- AR-01 tại BP-A: 80 triệu.
- AR-02 tại BP-B: 50 triệu.
- Tiền gửi NH-01: 40 triệu.

Sau khi thu 20 triệu cho AR-01:

| Đối tượng | Trước thử | Biến động | Sau thử |
| --- | ---: | ---: | ---: |
| AR-01 tại BP-A | 80 | -20 | **60** |
| AR-02 tại BP-B | 50 | 0 | **50** |
| Tiền gửi NH-01 | 40 | +20 | **60** |

Kiểm tra:

- Khoản thu được áp đúng AR-01/BP-A.
- AR-02/BP-B không bị ảnh hưởng.
- Tiền gửi tăng tương ứng.
- Chứng từ thu có tham chiếu đúng khoản mở.
- Không có giao dịch thu trùng.
- Giao dịch thử được đánh dấu và loại khỏi biên bản số dư snapshot 20:00.

Đây là phép thử trên bản sao sau R2. Không sửa lại số dư baseline hoặc cộng giao dịch thử vào báo cáo migration gốc.

## 18. Tính thời điểm quyết định rollback

Quyết định cutover phải tính cả thời gian khôi phục, xác minh và dự phòng; không chỉ dựa vào thời điểm dự kiến hoàn tất R2.

### 18.1. Đồng hồ CD-09

| Giờ | Mốc và bằng chứng |
| --- | --- |
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ/interface, chụp số dư nguồn và xác nhận bản phục hồi |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo dependency |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ |

Nếu tiếp tục theo ước lượng lúc 22:10, R2 chỉ được xác nhận lúc 23:10.

### 18.2. Tính cửa sổ rollback

Rollback cần:

- 45 phút khôi phục.
- 15 phút xác minh.
- 15 phút dự phòng.

Tổng thời gian cần là 75 phút. Hạn đưa hệ thống trở lại phục vụ là 00:00 ngày 01/10:

`00:00 ngày 01/10 - 75 phút = 22:45 ngày 30/09`

Vì vậy, **22:45 là mốc quyết định cuối cùng để bắt đầu rollback**. Nếu đợi tới 23:10, chỉ còn 50 phút đến 00:00, thiếu 25 phút so với cửa sổ cần thiết và không còn thời gian dự phòng.

### 18.3. Quyết định trong ca chính

Tại 22:10:

- Trưởng vận hành báo không còn đủ cửa sổ dự phòng.
- Chủ nghiệp vụ không ký số liệu R1.
- Ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45.
- Không chờ tới 23:10 để xem R2 có hoàn tất hay không.

Đây là quyết định dựa trên tính đúng dữ liệu, chữ ký nghiệp vụ và thời gian khôi phục, không chỉ dựa vào tiến độ kỹ thuật.

## 19. Điều kiện cho lần diễn tập độc lập tiếp theo

Phụ lục nêu một lần diễn tập độc lập tiếp theo, trong đó R2 đúng khóa và thử giao dịch hoàn tất trước 22:35. Đây là một lượt rehearsal riêng, không được cộng vào kết quả của ca R1 đã hoãn.

Chỉ phê duyệt khi có bằng chứng xác nhận tất cả điều kiện:

- Số dư và chi tiết đối tượng đúng.
- Mapping đúng, không duplicate hoặc orphan.
- Quyền truy cập và phân quyền hợp lệ.
- Kết nối, interface và tác vụ nền hoạt động.
- Khả năng phục hồi/rollback đã xác minh.
- Nhân sự trực và escalation sẵn sàng.
- Giao dịch thử hoàn tất trước mốc 22:35.
- Finance, Warehouse và Operations hoàn tất xác nhận thuộc phạm vi của họ.

Không dùng việc hoàn thành trước 22:35 làm điều kiện duy nhất. Nếu số dư, phân quyền, kết nối, phục hồi hoặc nhân sự trực chưa đạt, vẫn không được phê duyệt.

## 20. Bàn giao, chữ ký và bằng chứng

### 20.1. Trách nhiệm ký

| Vai trò | Nội dung xác nhận |
| --- | --- |
| Trưởng tài chính | Đối chiếu công nợ và sổ cái |
| Trưởng kho | Số lượng và giá trị tồn kho |
| Trưởng vận hành | Thời gian, trạng thái hệ thống và khả năng phục hồi |
| Ban chỉ đạo | Quyết định cuối cùng tiếp tục, hoãn hoặc chuyển phương án |

Chủ nghiệp vụ có quyền không ký khi dữ liệu R1 sai. Không dùng chữ ký kỹ thuật thay cho xác nhận nghiệp vụ.

### 20.2. Bộ bằng chứng cần lưu

- Mã lượt chạy R1/R2 và công cụ tương ứng.
- Snapshot nguồn, thời điểm và phạm vi cutoff.
- Mapping version trước/sau sửa.
- Khóa sai và khóa đúng.
- Báo cáo chênh lệch theo từng đối tượng và tổng.
- Số lượng, số tiền, due date và account.
- Bảng cân đối thử và đối chiếu sổ phụ/GL.
- Log reset/đảo R1 và kết quả R2.
- Reject log của nhánh BP-B riêng.
- Bằng chứng thu thử 20 triệu trên bản sao.
- Danh sách OFF-09 và cách nhập sau mở lại.
- Người thực hiện, người kiểm tra, thời điểm và quyết định.
- Chữ ký Finance, Warehouse, Operations và Steering Committee.

### 20.3. Phân biệt ba loại hồ sơ

- **Nhật ký kỹ thuật:** run ID, tool log, input/output, error và timestamp.
- **Biên bản đối chiếu nghiệp vụ:** số dư, chi tiết, delta, ngoại lệ và xác nhận owner.
- **Biên bản quyết định dự án:** GO/NO-GO, hoãn, rollback, người có thẩm quyền và lý do.

Ba loại hồ sơ liên kết với nhau nhưng không thay thế nhau.

## 21. Runbook phân loại và xử lý chênh lệch

| Dấu hiệu | Nhóm nguyên nhân cần kiểm tra | Hành động |
| --- | --- | --- |
| Tổng đúng nhưng từng partner sai | Mapping | Dừng ký, so source key/target key và due date |
| Số dòng đúng nhưng có orphan | Master data/dependency | Kiểm tra thứ tự load và reject log |
| Chênh lệch nhỏ lặp theo từng dòng | Rounding | Kiểm tra precision, cấp làm tròn và rule |
| Ngoại tệ đúng nhưng nội tệ lệch | FX | Kiểm tra rate type/date/source và conversion |
| Chỉ một phía có giao dịch | Cutoff/timing | Kiểm tra commit time, queue và pending list |
| GL cân nhưng subledger sai | Mapping hoặc control account | Đối chiếu theo đối tác/chứng từ và tài khoản |
| Số dư tài sản bị tăng | Ghi trùng net/gross | Tách nguyên giá, hao mòn và giá trị còn lại |
| R2 tạo thêm dòng | Retry/load chồng | Dừng, tra run history và reset/đảo đúng quy trình |

### 21.1. Trình tự xử lý ngoại lệ

1. Dừng bước phụ thuộc nếu sai lệch có thể lan rộng.
2. Bảo toàn snapshot, log và output.
3. Phân loại nguyên nhân sơ bộ.
4. Xác định object/account/process bị ảnh hưởng.
5. Tính lại chênh lệch theo quy ước thống nhất.
6. Gán owner và hành động khắc phục.
7. Sửa mapping/rule/dữ liệu trong môi trường được phép.
8. Reset/đảo hoặc chạy lại theo quy trình có kiểm soát.
9. Đối chiếu lại chi tiết và tổng.
10. Xin sign-off đúng thẩm quyền.

## 22. Bộ test SIT/UAT tham chiếu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| MRC-01 | Chốt snapshot lúc 20:00 ngày 30/09/2026 | Có timestamp, phạm vi, số dòng và số dư nguồn |
| MRC-02 | Nạp AR-01 và AR-02 với mapping đúng | AR-01 → BP-A; AR-02 → BP-B |
| MRC-03 | Tái hiện R1 hoán đổi hai partner | Phát hiện BP-A -30 và BP-B +30 |
| MRC-04 | Chỉ đối chiếu số dòng và tổng AR | Test chứng minh tổng 130 không đủ để pass |
| MRC-05 | Kiểm tra due date | AR-01 quá hạn; AR-02 chưa đến hạn tại cutoff |
| MRC-06 | Đối chiếu Trial Balance | Tổng Nợ 350 và Tổng Có 350 |
| MRC-07 | Kiểm tra FA-01 | Nguyên giá 120, hao mòn 30, net 90; không ghi trùng 90 vào GL |
| MRC-08 | Kiểm tra rounding rule | Cùng precision/cấp làm tròn; phần dư theo policy |
| MRC-09 | Kiểm tra FX rule với fixture ngoại tệ được phê duyệt | Rate type/date/source và conversion được truy vết |
| MRC-10 | Kiểm tra giao dịch sau cutoff | Không cộng vào snapshot 20:00; có danh sách pending |
| MRC-11 | Reset/đảo R1 rồi chạy R2 | Mỗi source key có đúng một dòng |
| MRC-12 | BP-B thiếu trường bắt buộc trong nhánh riêng | BP-B/AR-02 bị reject có lý do; không tạo orphan |
| MRC-13 | Thu thử 20 triệu cho AR-01 trên bản sao sau R2 | BP-A còn 60, BP-B còn 50, NH-01 thành 60 |
| MRC-14 | Xử lý OFF-09 lúc 21:55 | Nhập đúng một lần trên hệ thống được chọn sau khi mở |
| MRC-15 | Kiểm tra quyết định rollback | Mốc 22:45 được tính và escalation trước deadline |
| MRC-16 | Rehearsal độc lập hoàn tất trước 22:35 | Chỉ GO nếu số dư, quyền, kết nối, phục hồi và trực đạt |

MRC-08 và MRC-09 là test phương pháp; CD-09 không cung cấp số liệu chênh lệch rounding hoặc tỷ giá để tính một kết quả số. MRC-12 là nhánh độc lập; MRC-13 là giao dịch thử trên bản sao sau R2; không cộng các kết quả đó vào snapshot 20:00.

## 23. Bài tập thực hành CD-09

### Đề bài

Công ty CT09 dùng VND. Snapshot nguồn chốt lúc 20:00 ngày 30/09/2026. Giá trị dưới đây tính bằng triệu đồng.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện |
| --- | --- | --- | ---: | --- |
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Đã đối chiếu sao kê |

Bảng cân đối thử có Nợ 350 và Có 350. Ở R1, AR-01 bị map sang BP-B và AR-02 bị map sang BP-A. Hệ thống vẫn có hai khoản phải thu và tổng AR 130. Ước lượng tại 22:10: sửa và chạy R2 mất 40 phút, xác minh 20 phút. Hạn hệ thống đã xác minh trở lại là 00:00; rollback cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng.

**Yêu cầu:**

1. Tính delta theo từng đối tác với quy ước đích trừ nguồn.
2. Giải thích vì sao tổng AR và GL cân nhưng R1 không đạt.
3. Xác định cách xử lý nguyên giá, hao mòn và giá trị còn lại của FA-01.
4. Nêu cách reset/đảo R1 và chạy R2 để không nạp chồng.
5. Tính mốc quyết định rollback cuối cùng.
6. Giải thích vì sao không chờ R2 dự kiến xác nhận lúc 23:10.
7. Nêu cách xử lý nhánh BP-B thiếu trường bắt buộc.
8. Tính số dư sau khi thu thử 20 triệu cho AR-01 trên bản sao.
9. Xác định cách xử lý OFF-09 phát sinh lúc 21:55.
10. Liệt kê chữ ký và bằng chứng cần có trước quyết định cuối.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- BP-A: nguồn 80, R1 nhận 50, delta -30.
- BP-B: nguồn 50, R1 nhận 80, delta +30.
- Tổng delta = 0 không làm hai đối tác đúng; R1 là lỗi mapping.
- Nợ: 130 + 60 + 120 + 40 = 350; Có: 30 + 70 + 250 = 350.
- FA-01: net 90 = gross 120 - accumulated depreciation 30; không cộng thêm 90 vào GL.
- R2 chỉ chạy sau khi sửa mapping và reset/đảo hợp lệ R1; mỗi source key đúng một dòng.
- 00:00 trừ 75 phút = 22:45 ngày 30/09. Không chờ 23:10 vì còn 50 phút, thiếu 25 phút so với cửa sổ rollback.
- Sau thu 20: BP-A còn 60; BP-B còn 50; NH-01 tăng lên 60.
- OFF-09 sau cutoff 20:00, không cộng vào snapshot; nhập đúng một lần trên hệ thống được chọn sau khi mở.
- Trưởng tài chính ký công nợ/GL; trưởng kho ký số lượng/giá trị; trưởng vận hành xác nhận thời gian/khả năng phục hồi; ban chỉ đạo quyết định cuối.

</details>

## 24. Checklist nghiệm thu đối chiếu migration

- [ ] Phạm vi, cutoff, timezone và snapshot nguồn được xác nhận.
- [ ] Giao dịch, batch và interface được khóa/kiểm soát theo kế hoạch.
- [ ] Source key và target key được đối chiếu đầy đủ.
- [ ] Mapping có version, owner và approval.
- [ ] Số dòng và tổng được đối chiếu theo loại đối tượng.
- [ ] Chi tiết theo partner, chứng từ, due date và account được kiểm tra.
- [ ] Sai lệch được phân loại rõ: mapping, rounding, FX hoặc timing.
- [ ] Rounding precision và FX rate rule có bằng chứng khi áp dụng.
- [ ] Số dư subledger khớp GL; không ghi trùng opening balance.
- [ ] Tài sản tách rõ gross, accumulated depreciation và net book value.
- [ ] R1 được giữ log; reset/đảo hợp lệ trước R2.
- [ ] R2 có run ID riêng và không nạp chồng.
- [ ] Nhánh BP-B reject được thử riêng và không tạo orphan.
- [ ] Giao dịch thu 20 triệu được thử trên bản sao, loại khỏi snapshot.
- [ ] OFF-09 được theo dõi riêng và nhập đúng một lần sau khi mở.
- [ ] Hai phương án migration dùng công cụ và nhật ký riêng.
- [ ] Không dùng Migration Cockpit nạp lại vào hệ thống vừa chuyển đổi.
- [ ] Mốc rollback 22:45 và thời gian phục hồi được xác nhận.
- [ ] Finance, Warehouse, Operations và Steering Committee ký đúng phạm vi.
- [ ] Run ID, timestamp, delta, người thực hiện/kiểm tra và quyết định được lưu.

**Điểm cần ghi nhớ:** một tổng số dư cân không chứng minh migration đúng. Hãy chốt đúng thời điểm, giữ nguyên khóa nguồn, đối chiếu từng đối tượng và tài khoản, phân biệt mapping với rounding/FX/timing, rồi chỉ chạy lại sau khi trạng thái lượt trước đã được xử lý hợp lệ. Với CD-09, R1 phải bị từ chối dù tổng AR 130 và Trial Balance 350/350 vẫn cân; sai lệch BP-A -30 và BP-B +30 là bằng chứng mapping sai. Mốc rollback cuối cùng là 22:45 ngày 30/09/2026. Quyết định cuối phải có đối chiếu nghiệp vụ, bằng chứng kỹ thuật và chữ ký đúng thẩm quyền.

