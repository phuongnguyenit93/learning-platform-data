# Tiền tệ, tỷ giá và quy tắc quy đổi theo chính sách được xác nhận

## 1. Mục tiêu của bài học

Trong dự án **ERP_IMPLEMENTATION**, thiết lập tiền tệ và tỷ giá thường được thực hiện ở giai đoạn thiết kế tổ chức và tài chính. Quyết định này ảnh hưởng đến cách ERP ghi nhận giao dịch, theo dõi công nợ, đánh giá số dư ngoại tệ, lập báo cáo pháp nhân, hợp nhất tập đoàn và trao đổi dữ liệu với ngân hàng, hệ thống hóa đơn hoặc đơn vị kinh doanh ở quốc gia khác.

Chủ đề này nằm trong chương **Cấu trúc tổ chức** vì tiền tệ không chỉ là thuộc tính của một chứng từ. Nó gắn với **doanh nghiệp, pháp nhân, đơn vị kế toán, ledger/sổ cái, kỳ kế toán, tài khoản, ngân hàng và đơn vị hợp nhất**. Một cấu hình tiền tệ sai ở cấp tổ chức có thể lan sang mọi giao dịch được ghi nhận sau đó.

Bài học hướng dẫn cách thiết kế và kiểm chứng:

1. Phân biệt đồng tiền giao dịch, đồng tiền ghi sổ/chức năng, đồng tiền địa phương và đồng tiền báo cáo tập đoàn.
2. Gắn chính sách tiền tệ với cấp doanh nghiệp, pháp nhân, company code, ledger và phạm vi báo cáo.
3. Xác định loại tỷ giá, nguồn tỷ giá, chiều yết giá, ngày áp dụng và quy tắc quy đổi.
4. Xử lý chênh lệch tỷ giá khi ghi nhận, thanh toán và đánh giá lại số dư cuối kỳ.
5. Thiết kế giao dịch liên công ty, hợp nhất, tích hợp tỷ giá, di chuyển dữ liệu và đối soát.
6. Xây dựng test case để chứng minh ERP áp dụng đúng chính sách đã được phê duyệt.

**Nguyên tắc quan trọng:** ERP phải thực hiện theo chính sách kế toán, tài chính, thuế và quản trị đã được doanh nghiệp xác nhận cho từng pháp nhân và thời điểm. Bài học cung cấp khung thiết kế và ví dụ số học; các tỷ giá, phương pháp kế toán, quy tắc thuế và yêu cầu pháp lý trong ví dụ không phải mặc định áp dụng cho mọi doanh nghiệp hoặc địa bàn.

## 2. Vì sao tiền tệ thuộc thiết kế cấu trúc tổ chức?

Một doanh nghiệp có thể có công ty mẹ, nhiều pháp nhân, chi nhánh, nhà máy, kho, đơn vị kinh doanh và hoạt động tại nhiều quốc gia. Những đơn vị này có thể giao dịch bằng nhiều đồng tiền, nhưng không nhất thiết cùng một đồng tiền ghi sổ hoặc cùng cách lập báo cáo.

Ví dụ:

- Công ty mẹ lập báo cáo quản trị tập đoàn bằng USD.
- Pháp nhân tại Việt Nam ghi sổ bằng VND theo chính sách được xác nhận.
- Pháp nhân tại Singapore ghi sổ bằng SGD.
- Hai pháp nhân có thể mua bán nội bộ bằng USD.
- Một pháp nhân có thể mua nguyên liệu bằng EUR, bán hàng bằng USD và thanh toán nhà cung cấp bằng EUR.

Nếu ERP chỉ có một trường “currency” chung, hệ thống sẽ không đủ thông tin để phân biệt số tiền gốc, số tiền ghi sổ, số tiền quy đổi phục vụ hợp nhất và số tiền thực thanh toán.

### 2.1. Những cấp tổ chức cần xem xét

| Cấp/đối tượng | Vai trò trong thiết kế tiền tệ |
| --- | --- |
| **Enterprise/group** | Xác định đồng tiền báo cáo tập đoàn, phạm vi hợp nhất và chính sách quy đổi phục vụ báo cáo |
| **Legal entity/pháp nhân** | Có tư cách pháp lý, nghĩa vụ báo cáo và chính sách kế toán áp dụng riêng |
| **Company code/accounting entity** | Đơn vị ghi nhận giao dịch và lập sổ/báo cáo theo cấu hình ERP; tên gọi tùy sản phẩm |
| **Ledger** | Tập hợp bút toán theo chuẩn mực/chính sách và mục đích báo cáo được thiết kế |
| **Business unit/branch/site** | Có thể có quy tắc quản trị, ngân hàng hoặc báo cáo quản trị riêng, nhưng không mặc nhiên là pháp nhân độc lập |
| **Bank account** | Có đồng tiền tài khoản, số dư và giao dịch ngân hàng theo hợp đồng với ngân hàng |
| **Customer/vendor contract** | Có thể quy định đồng tiền báo giá, hóa đơn, thanh toán hoặc điều khoản quy đổi |

**Không được đồng nhất chi nhánh, business unit và pháp nhân.** Cấu trúc tổ chức và cách hạch toán phải dựa trên mô hình pháp lý/kế toán thực tế. Một công ty có nhiều kho không nhất thiết cần nhiều company code; một nhóm có nhiều pháp nhân có thể cần các ledger và chính sách riêng.

### 2.2. Câu hỏi phải chốt trước khi cấu hình

- Pháp nhân nào là đơn vị ghi sổ và lập báo cáo tài chính?
- Đồng tiền chức năng/ghi sổ của từng pháp nhân được xác định theo căn cứ nào?
- Có ledger bổ sung hoặc chuẩn báo cáo khác cần theo dõi không?
- Đồng tiền báo cáo tập đoàn là gì và quy tắc quy đổi hợp nhất được phê duyệt ra sao?
- Những đồng tiền nào được phép giao dịch, lập hóa đơn và thanh toán?
- Tỷ giá do ai cung cấp, ai phê duyệt, áp dụng cho ngày nào?
- Dữ liệu lịch sử và công nợ ngoại tệ đang mở sẽ được chuyển như thế nào?

## 3. Phân biệt các loại đồng tiền

Tên trường trong từng ERP có thể khác nhau. Cần thống nhất **ý nghĩa nghiệp vụ**, sau đó mới ánh xạ vào trường cấu hình của sản phẩm.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Transaction/document currency** | Đồng tiền thể hiện giá trị gốc của đơn hàng, hóa đơn, công nợ hoặc thanh toán | Hóa đơn nhà cung cấp 10.000 USD |
| **Functional currency** | Đồng tiền của môi trường kinh tế chính mà pháp nhân hoạt động; được xác định theo chính sách và chuẩn mực kế toán áp dụng | Pháp nhân có functional currency là VND |
| **Local/company-code currency** | Đồng tiền được cấu hình để ghi nhận/báo cáo tại company code trong ERP; thường được gọi là local currency trong sản phẩm | Company code VN01 dùng VND |
| **Group/reporting currency** | Đồng tiền dùng tổng hợp hoặc trình bày báo cáo cấp tập đoàn | Tập đoàn báo cáo bằng USD |
| **Payment/bank-account currency** | Đồng tiền của tài khoản ngân hàng hoặc khoản tiền thực nhận/thực trả | Tài khoản ngân hàng nhận EUR |
| **Tax/statutory currency** | Đồng tiền hoặc cách trình bày phục vụ báo cáo nghĩa vụ cụ thể nếu chính sách/quy định yêu cầu riêng | Một biểu mẫu cần thể hiện số tiền theo quy tắc đã xác nhận |

**Functional currency và local currency không nên mặc nhiên coi là cùng một khái niệm.** Trong nhiều thiết kế, hai giá trị có thể trùng nhau; nhưng tên gọi “local currency” trong phần mềm là nhãn cấu hình, còn functional currency là kết luận kế toán về môi trường kinh tế của pháp nhân theo khuôn khổ áp dụng. Người có thẩm quyền về kế toán phải xác nhận trước khi cấu hình.

### 3.1. Ví dụ phân biệt trên một giao dịch

Pháp nhân VN01 ghi sổ bằng VND, mua dịch vụ từ nhà cung cấp và nhận hóa đơn 5.000 EUR. Nếu tỷ giá được duyệt cho ngày ghi nhận là 27.000 VND/EUR, ERP có thể lưu:

- Số tiền chứng từ: **5.000 EUR**.
- Tỷ giá áp dụng: **27.000 VND/EUR**.
- Giá trị quy đổi ghi sổ: **135.000.000 VND**.
- Giá trị báo cáo tập đoàn: được tính theo quy tắc hợp nhất và tỷ giá báo cáo tương ứng, nếu thuộc phạm vi.

Giữ số tiền gốc và tỷ giá giúp người dùng truy ngược công nợ, thanh toán và chênh lệch. Nếu chỉ lưu 135 triệu VND, doanh nghiệp sẽ khó xác định còn phải trả bao nhiêu EUR và tính chênh lệch khi thanh toán.

## 4. Thiết kế cấu trúc tổ chức và ledger trước khi gán tiền tệ

Trước khi mở cấu hình currency, lập bảng tổ chức và ledger có thẩm quyền. Không chọn đồng tiền chỉ vì tên quốc gia hoặc vị trí văn phòng.

| Mã minh họa | Phạm vi | Đồng tiền ghi sổ/local được duyệt | Đồng tiền báo cáo tập đoàn | Ghi chú |
| --- | --- | --- | --- | --- |
| **VN01** | Pháp nhân Việt Nam | VND | USD | Cần xác nhận functional currency và ledger |
| **SG01** | Pháp nhân Singapore | SGD | USD | Có giao dịch nội bộ với VN01 |
| **US01** | Pháp nhân Hoa Kỳ | USD | USD | Cần xác nhận ledger và chính sách riêng |

Đây là bảng minh họa, không kết luận đồng tiền chức năng của bất kỳ pháp nhân thật nào. Khi thiết kế, bổ sung:

- Mã pháp nhân, tên pháp lý và quốc gia.
- Company code hoặc đơn vị ghi sổ tương ứng.
- Ledger chính và ledger bổ sung nếu có.
- Chart of accounts, fiscal calendar, kỳ mở/đóng và chính sách hạch toán.
- Đồng tiền ghi sổ, functional currency đã được xác nhận và group currency.
- Đồng tiền giao dịch được phép và quy tắc xử lý ngoại lệ.
- Tài khoản chênh lệch tỷ giá, tài khoản làm tròn và tài khoản chênh lệch quy đổi nếu được phê duyệt.
- Owner nghiệp vụ, owner dữ liệu tỷ giá và người phê duyệt cấu hình.

### 4.1. Gắn currency vào đúng cấp

Một số quyết định có thể nằm ở cấp:

- **Enterprise/group:** group currency và chính sách hợp nhất.
- **Pháp nhân/company code:** local/functional currency, kỳ kế toán và quy tắc ghi sổ.
- **Ledger:** chuẩn báo cáo, loại tiền bổ sung và cách đánh giá/translation theo thiết kế.
- **Customer/vendor:** đồng tiền mặc định giao dịch hoặc điều khoản hợp đồng; vẫn cần cho phép ngoại lệ theo quyền.
- **Bank account:** đồng tiền tài khoản, ngân hàng và cách ghi nhận giao dịch.
- **Transaction/document:** đồng tiền thực tế của đơn, hóa đơn, công nợ và thanh toán.

Không nên lưu cùng một chính sách ở nhiều cấp mà không xác định thứ tự ưu tiên. Ví dụ đồng tiền mặc định của nhà cung cấp có thể được dùng khi tạo đơn, nhưng hợp đồng cụ thể có thể quy định một đồng tiền khác; ERP cần quy tắc kế thừa và quyền thay đổi rõ ràng.

### 4.2. Mối quan hệ với chart of accounts và fiscal calendar

Tiền tệ ảnh hưởng cách ghi nhận giá trị trên tài khoản, nhưng không thay thế thiết kế tài khoản. Cần xác định:

- Tài khoản tiền mặt/ngân hàng theo từng đồng tiền hoặc cách quản lý số dư ngoại tệ.
- Công nợ phải thu/phải trả có theo dõi số dư theo đồng tiền giao dịch hay không.
- Tài khoản doanh thu, chi phí, thuế và tài sản dùng giá trị ghi sổ nào.
- Tài khoản chênh lệch tỷ giá đã thực hiện/chưa thực hiện và chênh lệch quy đổi hợp nhất.
- Kỳ đánh giá lại, ngày chốt tỷ giá và cách đảo bút toán theo chính sách.

Một tài khoản GL có thể nhận nhiều đồng tiền giao dịch trong khi số dư sổ được trình bày bằng đồng tiền ghi sổ. Thiết kế phải kiểm tra khả năng theo dõi open item, số dư gốc và báo cáo chi tiết của ERP.

## 5. Xây dựng chính sách tiền tệ và tỷ giá

Không bắt đầu bằng việc nhập một bảng tỷ giá vào ERP. Trước hết cần một **currency and exchange-rate policy register** có chủ sở hữu, phạm vi và phiên bản.

| Trường chính sách | Nội dung cần ghi |
| --- | --- |
| Policy ID/version | Mã và phiên bản có hiệu lực |
| Pháp nhân/ledger | Phạm vi tổ chức chịu chính sách |
| Currency pair | Đồng tiền gốc và đồng tiền đích |
| Rate type | Loại tỷ giá và mục đích sử dụng |
| Rate source | Nguồn được chấp thuận và người chịu trách nhiệm |
| Quotation | Cách yết giá, chiều quy đổi và đơn vị |
| Effective date/time | Ngày/giờ hiệu lực, múi giờ và lịch ngày nghỉ |
| Business event | Đơn hàng, ghi nhận hóa đơn, thanh toán, đánh giá lại hoặc hợp nhất |
| Conversion rule | Phép tính, thứ tự chuyển đổi, cross rate nếu có |
| Precision/rounding | Số chữ số, cách làm tròn và nơi ghi sai số |
| Exception/fallback | Xử lý khi thiếu tỷ giá hoặc dữ liệu bất thường |
| Approval/audit | Người lập, người duyệt, lịch sử thay đổi và bằng chứng |

### 5.1. Tách chính sách theo mục đích

Một doanh nghiệp có thể cần nhiều loại tỷ giá:

| Loại tỷ giá minh họa | Mục đích có thể dùng | Điều cần xác nhận |
| --- | --- | --- |
| **Spot/transaction rate** | Ghi nhận giao dịch tại một thời điểm | Nguồn và ngày áp dụng theo loại nghiệp vụ |
| **Closing rate** | Đánh giá số dư hoặc phục vụ báo cáo cuối kỳ theo chính sách | Ngày chốt, phạm vi khoản mục và ledger |
| **Average rate** | Quy đổi một tập giao dịch trong kỳ nếu phương pháp được phép | Cách xác định bình quân, ngoại lệ và điều kiện áp dụng |
| **Historical rate** | Giữ tỷ giá lịch sử cho khoản mục hoặc vốn theo chính sách hợp nhất | Ngày gốc, nguồn và quy tắc lưu trữ |
| **Budget/planning rate** | Lập ngân sách, dự báo và phân tích biến động | Kỳ ngân sách, phiên bản kế hoạch và owner |
| **Tax/customs/contract rate** | Dùng cho mục đích riêng khi yêu cầu áp dụng quy định/hợp đồng | Căn cứ, phạm vi, ngày hiệu lực và quyền sử dụng |

Tên loại tỷ giá và cách sử dụng khác nhau theo chuẩn mực, chính sách và sản phẩm ERP. **Không dùng một loại tỷ giá duy nhất cho mọi nghiệp vụ** chỉ để giảm số lượng cấu hình.

## 6. Nguồn tỷ giá, chiều yết giá và ngày áp dụng

### 6.1. Nguồn cung cấp tỷ giá

Nguồn có thể là ngân hàng, nhà cung cấp dữ liệu thị trường, nguồn chính thức được doanh nghiệp phê duyệt hoặc bảng tỷ giá nội bộ do Treasury quản trị. Cần ghi:

- Nguồn và loại tỷ giá được lấy (mua/bán/trung bình hoặc loại riêng).
- Thời điểm lấy, múi giờ, ngày nghỉ và lịch cập nhật.
- Ai được quyền nạp, sửa, phê duyệt và phát hành tỷ giá.
- Cơ chế kiểm tra dữ liệu thiếu, trùng, sai chiều hoặc biến động bất thường.
- Cách xử lý khi nguồn chính ngừng cung cấp.
- Bằng chứng và lịch sử tỷ giá đã dùng cho giao dịch cũ.

Không tự chọn tỷ giá mua, bán hay trung bình theo cảm tính. Treasury/Finance phải xác nhận loại nguồn theo mục đích và quy trình.

### 6.2. Chiều yết giá và công thức

Luôn ghi rõ đơn vị của tỷ giá. Ví dụ:

**1 USD = 25.000 VND** có nghĩa là 25.000 VND cho mỗi 1 USD.

Với 10.000 USD:

\[
10.000\ \text{USD}\times25.000\ \frac{\text{VND}}{\text{USD}}
=250.000.000\ \text{VND}
\]

Nếu hệ thống lưu chiều ngược **1 VND = 0,00004 USD**, phép tính sẽ khác chiều:

\[
250.000.000\ \text{VND}\times0,00004\ \frac{\text{USD}}{\text{VND}}
=10.000\ \text{USD}
\]

Một lỗi phổ biến là nhập 25.000 nhưng cấu hình đang hiểu là USD/VND thay vì VND/USD, khiến kết quả bị đảo. Cần kiểm tra **currency pair, base currency, quote currency, direct/indirect quotation và quy tắc invert** trên chính sản phẩm ERP.

### 6.3. Chọn ngày tỷ giá theo sự kiện

Một quy trình có nhiều mốc ngày:

| Mốc | Ví dụ | Câu hỏi cần chốt |
| --- | --- | --- |
| Ngày đơn hàng | Ngày xác nhận PO/SO | Có dùng để định giá hợp đồng hay chỉ để tham khảo? |
| Ngày giao hàng/nhận hàng | Ngày hàng được bàn giao | Có phải mốc ghi nhận kế toán theo chính sách? |
| Ngày hóa đơn | Ngày hóa đơn được lập/nhận | Tỷ giá dùng ghi nhận công nợ theo quy tắc nào? |
| Ngày hạch toán | Accounting/posting date | Có khác ngày chứng từ hoặc ngày nghiệp vụ không? |
| Ngày thanh toán | Ngày ngân hàng thực hiện/ghi có | Tỷ giá thực tế hay tỷ giá được xác nhận dùng để ghi nhận? |
| Ngày đánh giá lại | Ngày cuối kỳ hoặc ngày định giá | Khoản mục nào được đánh giá và dùng rate type nào? |
| Ngày hợp nhất | Ngày lập báo cáo tập đoàn | Tỷ giá quy đổi nào áp dụng cho từng loại khoản mục? |

Không mặc định ngày tạo đơn là ngày tỷ giá ghi nhận kế toán. Quy tắc phải chỉ rõ **event, date field, rate type, timezone và fallback**. Nếu giao dịch được nhập muộn, phải xác định dùng ngày nghiệp vụ hay ngày ghi sổ theo chính sách đã duyệt.

## 7. Quy tắc quy đổi và độ chính xác số học

### 7.1. Quy trình quy đổi

Một quy tắc quy đổi cần mô tả:

1. Đồng tiền nguồn và đồng tiền đích.
2. Số tiền gốc và độ chính xác đầu vào.
3. Loại tỷ giá, nguồn, ngày và chiều yết giá.
4. Công thức quy đổi và cách xử lý cross rate.
5. Số chữ số thập phân của đồng tiền đích.
6. Quy tắc làm tròn tại dòng, chứng từ hay tổng.
7. Tài khoản xử lý sai số làm tròn nếu có.
8. Cách lưu số tiền gốc, tỷ giá, số quy đổi và lịch sử.

### 7.2. Làm tròn không chỉ là định dạng hiển thị

Phân biệt:

- **Precision:** Độ chính xác số học được lưu/tính.
- **Currency decimal places:** Số chữ số thập phân được cấu hình cho đồng tiền.
- **Display format:** Cách hiển thị dấu tách hàng nghìn, dấu thập phân và ký hiệu.
- **Rounding method:** Làm tròn gần nhất, lên, xuống hoặc phương pháp khác đã được duyệt.
- **Rounding level:** Làm tròn ở từng dòng, từng chứng từ hay tổng hợp.

Ví dụ ba dòng có giá trị quy đổi chưa làm tròn là 0,335 đơn vị. Nếu làm tròn từng dòng đến hai chữ số theo phương pháp gần nhất, tổng hiển thị có thể là 0,34 × 3 = 1,02. Nếu cộng trước rồi làm tròn, 0,335 × 3 = 1,005 có thể cho kết quả 1,01 theo phương pháp tương ứng. Chênh lệch 0,01 không lớn trong ví dụ, nhưng có thể tích lũy ở khối lượng giao dịch lớn.

ERP cần lưu **giá trị gốc và kết quả quy đổi có thể truy vết**, đồng thời dùng cùng quy tắc giữa chứng từ, bút toán, báo cáo và interface. Không thay đổi giá trị số chỉ để làm cho PDF hiển thị đẹp.

### 7.3. Cross rate và quy đổi nhiều bước

Nếu không có tỷ giá trực tiếp giữa hai đồng tiền, chính sách có thể cho phép quy đổi qua đồng tiền trung gian. Ví dụ quy đổi EUR sang VND qua USD. Cần xác nhận:

- Cặp tỷ giá thành phần và cùng mốc hiệu lực.
- Chiều yết giá của từng cặp.
- Công thức nhân/chia và thứ tự làm tròn.
- Có được dùng tỷ giá trung gian cho mục đích nghiệp vụ đó không.
- Cách ghi lại các tỷ giá thành phần để tái lập phép tính.

Không tự ghép hai tỷ giá ở ngày khác nhau hoặc loại rate khác nhau nếu chính sách không cho phép.

## 8. Tác động đến giao dịch mua, bán và công nợ

Tiền tệ phải được thiết kế xuyên suốt từ đơn hàng đến thanh toán, không chỉ ở màn hình kế toán.

### 8.1. Procure-to-Pay (P2P)

Một luồng mua hàng ngoại tệ có thể gồm:

1. Nhà cung cấp báo giá bằng USD/EUR.
2. PO lưu đồng tiền hợp đồng, giá, điều kiện thanh toán và tỷ giá tham khảo nếu có.
3. Nhận hàng xác nhận số lượng, không tự thay đổi số tiền công nợ nếu chưa có sự kiện ghi nhận.
4. Hóa đơn nhà cung cấp ghi nhận công nợ theo đồng tiền chứng từ và quy tắc kế toán.
5. Thanh toán có thể dùng đồng tiền khác hoặc cùng đồng tiền; cần quy tắc chuyển đổi và phí ngân hàng.
6. ERP ghi nhận chênh lệch tỷ giá theo chính sách khi thanh toán và đánh giá lại số dư còn mở.

### 8.2. Order-to-Cash (O2C)

Với bán hàng ngoại tệ:

- Báo giá và SO có thể dùng đồng tiền khách hàng yêu cầu.
- Hóa đơn lưu đồng tiền chứng từ và giá trị ghi sổ quy đổi.
- Khoản phải thu theo dõi số tiền gốc còn mở.
- Tiền thu thực tế có thể về tài khoản ngân hàng bằng đồng tiền khác.
- ERP cần phân bổ khoản thu, xử lý phí, chênh lệch tỷ giá và số dư còn lại.

### 8.3. Phân biệt đồng tiền giao dịch và đồng tiền ngân hàng

Ví dụ hóa đơn phải thu 10.000 USD nhưng khách chuyển khoản bằng VND theo thỏa thuận. ERP phải biết:

- Công nợ gốc là 10.000 USD.
- Số tiền thực nhận là bao nhiêu VND.
- Tỷ giá/thỏa thuận quy đổi được áp dụng.
- Phí ngân hàng và khoản thiếu/thừa được xử lý thế nào.
- Khoản phải thu được đóng hoàn toàn hay còn số dư.

Không coi số tiền ngân hàng nhận được là đủ để tự động đóng công nợ nếu chưa đối chiếu với số tiền và quy tắc thanh toán của chứng từ.

## 9. Chênh lệch tỷ giá đã thực hiện và chưa thực hiện

### 9.1. Chênh lệch đã thực hiện (realized FX)

Thường phát sinh khi một khoản phải thu/phải trả ngoại tệ được tất toán hoặc thanh toán một phần ở tỷ giá khác tỷ giá ghi nhận ban đầu. Cần xác định:

- Số tiền gốc được thanh toán.
- Giá trị ghi sổ tương ứng của phần được tất toán.
- Số tiền quy đổi theo tỷ giá thanh toán được duyệt.
- Phí/chiết khấu/khấu trừ nếu có.
- Tài khoản ghi nhận lãi/lỗ tỷ giá theo chart of accounts.

### 9.2. Chênh lệch chưa thực hiện (unrealized FX)

Có thể phát sinh khi đánh giá lại các khoản mục tiền tệ còn mở tại ngày chốt kỳ theo chính sách. Ví dụ công nợ phải thu USD chưa được thanh toán được đánh giá lại bằng tỷ giá cuối kỳ. Hệ thống cần:

- Xác định khoản mục thuộc phạm vi đánh giá lại.
- Chọn rate type và ngày tỷ giá đúng.
- Tính giá trị quy đổi mới và chênh lệch so với giá trị đang ghi sổ.
- Ghi bút toán đánh giá lại và giữ liên kết đến open item.
- Xử lý đảo bút toán hoặc cơ chế tất toán theo chính sách ở kỳ sau.

Không đánh giá lại mọi tài khoản chỉ vì có số dư ngoại tệ. Phạm vi khoản mục, cách trình bày và cách xử lý phụ thuộc chính sách kế toán được xác nhận.

### 9.3. Phân biệt với chênh lệch quy đổi hợp nhất

Chênh lệch khi quy đổi báo cáo của một pháp nhân có functional currency khác đồng tiền báo cáo tập đoàn là một vấn đề riêng. Nó không tự động là realized/unrealized FX của một hóa đơn. Cần phân biệt:

- Chênh lệch phát sinh từ giao dịch ngoại tệ của pháp nhân.
- Chênh lệch do đánh giá lại khoản mục tiền tệ còn mở.
- Chênh lệch do dịch chuyển báo cáo của hoạt động nước ngoài sang đồng tiền trình bày tập đoàn.
- Chênh lệch do giao dịch nội bộ và quá trình loại trừ khi hợp nhất.

Tài khoản, ledger và nơi trình bày chênh lệch phải theo chuẩn mực/chính sách báo cáo áp dụng. Không gộp tất cả vào một tài khoản “FX gain/loss” nếu doanh nghiệp cần phân loại riêng.

## 10. Ví dụ số học: hóa đơn USD và thanh toán ở tỷ giá khác

**Giả định hoàn toàn cho mục đích học tập:** Pháp nhân VN01 có đồng tiền ghi sổ VND; hóa đơn phải thu **10.000 USD**. Chính sách mô phỏng đã duyệt tỷ giá ghi nhận **25.000 VND/USD**, tỷ giá đánh giá cuối kỳ **25.100 VND/USD** và tỷ giá nhận tiền **25.200 VND/USD**. Bỏ qua thuế, phí ngân hàng và các khoản điều chỉnh khác.

### 10.1. Ghi nhận hóa đơn

\[
10.000\ \text{USD}\times25.000
=250.000.000\ \text{VND}
\]

Theo mô hình kế toán minh họa:

| Tài khoản | Nợ | Có |
| --- | ---: | ---: |
| Phải thu khách hàng | 250.000.000 VND | — |
| Doanh thu | — | 250.000.000 VND |

ERP phải lưu cả **10.000 USD**, tỷ giá **25.000** và giá trị ghi sổ **250.000.000 VND**.

### 10.2. Đánh giá lại cuối kỳ

Giá trị phải thu theo tỷ giá đánh giá cuối kỳ:

\[
10.000\times25.100=251.000.000\ \text{VND}
\]

Chênh lệch so với giá trị đang ghi sổ:

\[
251.000.000-250.000.000
=1.000.000\ \text{VND}
\]

Theo giả định tỷ giá VND/USD tăng và chính sách mô phỏng coi đây là khoản phải thu ngoại tệ được đánh giá lại, giá trị quy đổi VND tăng 1 triệu. Bút toán minh họa có thể là Nợ phải thu 1.000.000 VND, Có lãi tỷ giá chưa thực hiện 1.000.000 VND. Cách ghi và việc đảo bút toán ở kỳ sau phải theo cấu hình/policy được duyệt.

### 10.3. Thu tiền ở tỷ giá khác

Khách thanh toán đủ 10.000 USD ở tỷ giá mô phỏng **25.200 VND/USD**:

\[
10.000\times25.200=252.000.000\ \text{VND}
\]

Chênh lệch tổng so với giá trị ghi nhận ban đầu:

\[
252.000.000-250.000.000
=\mathbf{2.000.000\ VND}
\]

Theo một cách mô phỏng có đảo bút toán đánh giá lại ở đầu kỳ mới, khoản 1 triệu đã ghi nhận chưa thực hiện được đảo, rồi khoản tất toán tạo chênh lệch đã thực hiện 2 triệu so với giá trị ghi nhận ban đầu. Kết quả lãi/lỗ từng kỳ phụ thuộc thời điểm đánh giá, đảo và tất toán; tổng ảnh hưởng qua các kỳ trong ví dụ phải đối chiếu được với chênh lệch 2 triệu.

**Không áp dụng bút toán ví dụ như quy tắc chung.** Một số ERP hoặc chính sách có thể xử lý revaluation và settlement khác, chẳng hạn giữ giá trị đánh giá lại đến khi tất toán. Finance phải xác nhận phương pháp, tài khoản và cách đảo trước khi cấu hình.

### 10.4. Kiểm tra sau tất toán

- Công nợ USD còn mở bằng 0 nếu thanh toán đủ.
- Số tiền nhận và đồng tiền tài khoản ngân hàng khớp sao kê.
- Chênh lệch tỷ giá và phí ngân hàng được tách theo chính sách.
- Bút toán đánh giá lại và đảo (nếu áp dụng) có tham chiếu kỳ và open item.
- Báo cáo công nợ, sổ cái và báo cáo lãi/lỗ tỷ giá khớp cùng thời điểm.

## 11. Giao dịch liên công ty (intercompany) và đa tiền tệ

Giao dịch liên công ty thường tạo ra hai phía ghi nhận ở hai pháp nhân. Mỗi phía có thể dùng đồng tiền ghi sổ khác nhau, dù hợp đồng liên công ty dùng cùng một đồng tiền giao dịch.

Ví dụ:

- VN01 bán hàng nội bộ cho SG01 bằng USD.
- VN01 ghi sổ VND; SG01 ghi sổ SGD.
- Hai bên phải thống nhất business transaction ID, invoice reference, đồng tiền giao dịch và điều khoản thanh toán.
- Mỗi pháp nhân quy đổi sang đồng tiền ghi sổ theo chính sách được phê duyệt của mình.
- Khi hợp nhất, số dư liên công ty và giao dịch nội bộ được đối chiếu/loại trừ theo quy trình hợp nhất.

### 11.1. Những điểm phải thống nhất hai phía

| Nội dung | Câu hỏi |
| --- | --- |
| Intercompany partner | Pháp nhân đối tác và mã đối tác nội bộ có khớp không? |
| Transaction currency | Hai bên dùng cùng đồng tiền trên chứng từ không? |
| Invoice/credit note | Số chứng từ và tham chiếu có thể ghép hai phía không? |
| Rate policy | Ngày và loại tỷ giá ở từng phía có được quy định không? |
| Payment/settlement | Thanh toán có thể bù trừ hay trả qua ngân hàng? |
| FX difference | Mỗi pháp nhân ghi nhận chênh lệch theo chính sách nào? |
| Reconciliation/elimination | Số dư đối tác có khớp và đủ điều kiện loại trừ không? |

Không ép hai pháp nhân có đồng tiền ghi sổ khác nhau phải ghi cùng một giá trị quy đổi nội tệ. Cần đối chiếu **số tiền giao dịch gốc và các khóa liên kết**, sau đó phân tích chênh lệch quy đổi theo từng policy.

## 12. Quy đổi báo cáo tập đoàn

Khi hợp nhất, báo cáo của các pháp nhân có thể phải được trình bày trong một đồng tiền tập đoàn. Cần thiết kế:

- Đồng tiền trình bày của tập đoàn.
- Danh sách pháp nhân và ledger tham gia hợp nhất.
- Loại tỷ giá áp dụng cho tài sản, nợ phải trả, thu nhập, chi phí, vốn và khoản mục đặc biệt theo chuẩn mực/chính sách.
- Ngày hiệu lực và nguồn tỷ giá.
- Quy tắc xử lý chênh lệch quy đổi và nơi trình bày.
- Xử lý giao dịch/số dư liên công ty và điều chỉnh hợp nhất.
- Lịch chốt dữ liệu và quy trình xác nhận từ các pháp nhân.

### 12.1. Phân biệt báo cáo pháp nhân và báo cáo tập đoàn

| Báo cáo | Đồng tiền và phạm vi | Owner |
| --- | --- | --- |
| Sổ cái pháp nhân VN01 | Đồng tiền ghi sổ của VN01 | Finance VN01 |
| Báo cáo quản trị nội bộ VN01 | Theo chính sách quản trị của pháp nhân | Finance/Management Control |
| Báo cáo hợp nhất | Đồng tiền trình bày tập đoàn, nhiều pháp nhân | Group Finance/Consolidation |
| Báo cáo ngân sách | Có thể dùng đồng tiền ngân sách và rate plan | FP&A |
| Báo cáo giao dịch ngoại tệ | Số tiền gốc, tỷ giá, số quy đổi và chênh lệch | Treasury/Finance |

Không lấy số đã quy đổi sang group currency làm thay thế cho sổ gốc của pháp nhân. Phải giữ số liệu pháp nhân và đường dẫn chuyển đổi để có thể giải thích chênh lệch giữa báo cáo riêng và báo cáo hợp nhất.

## 13. Thuế, hóa đơn và quy tắc tiền tệ địa phương

Đồng tiền giao dịch, đồng tiền thể hiện hóa đơn, đồng tiền ghi sổ và đồng tiền báo cáo có thể không trùng nhau. Thiết kế cần có chủ thể chuyên môn xác nhận:

- Hóa đơn/biểu mẫu có được phép thể hiện ngoại tệ trong tình huống đó không?
- Trường tỷ giá, ngày tỷ giá và số tiền quy đổi nào phải hiển thị?
- Quy tắc tính thuế và làm tròn dùng số tiền nào, tại cấp dòng hay tổng?
- Báo cáo nghĩa vụ có yêu cầu đồng tiền hoặc định dạng riêng không?
- Hóa đơn điều chỉnh, trả hàng và thanh toán ngoại tệ dùng tham chiếu nào?
- Có quy định chuyển tiếp khi chính sách thay đổi không?

**Không suy ra yêu cầu pháp lý chỉ từ cấu hình ERP hoặc ví dụ số học.** Thuế/Pháp chế/Kế toán cần xác minh văn bản còn hiệu lực, phạm vi pháp nhân và loại giao dịch, sau đó ký requirement baseline. Khi chưa xác nhận, ghi Pending validation và không dùng làm tiêu chí pháp lý đã đạt.

## 14. Tích hợp tỷ giá và quản trị nguồn dữ liệu

Tỷ giá có thể được nhập thủ công, tải từ nguồn được phê duyệt hoặc nhận qua dịch vụ dữ liệu. Dù theo cách nào, ERP phải lưu được nguồn, thời điểm, loại tỷ giá và người/tiến trình cập nhật.

### 14.1. Luồng quản trị tỷ giá

~~~mermaid
flowchart TD
    A["Nguồn tỷ giá được phê duyệt"] --> B["Nhận hoặc nhập tỷ giá"]
    B --> C["Kiểm tra currency pair, chiều yết giá, ngày và loại rate"]
    C --> D{"Dữ liệu hợp lệ và đủ thẩm quyền?"}
    D -->|Không| E["Đưa vào hàng đợi lỗi / yêu cầu xác minh"]
    E --> B
    D -->|Có| F["Phê duyệt và phát hành rate"]
    F --> G["ERP rate table"]
    G --> H["Giao dịch / đánh giá lại / báo cáo"]
    H --> I["Audit, reconciliation và monitoring"]
~~~

### 14.2. Kiểm soát rate master

- Tách quyền tạo, phê duyệt và sử dụng tỷ giá theo chính sách.
- Kiểm tra cặp tiền, ngày, rate type, chiều yết giá và số chữ số.
- Cảnh báo tỷ giá biến động bất thường so với ngưỡng được duyệt.
- Không cho nạp trùng hoặc sửa tỷ giá lịch sử mà không có phê duyệt.
- Lưu bản ghi cũ, bản ghi mới, lý do, người thực hiện và ngày hiệu lực.
- Có quy trình khi thiếu rate, ngày nghỉ, nguồn ngừng hoạt động hoặc rate đến muộn.
- Ghi lại rate ID đã dùng trên giao dịch để có thể tái lập phép tính.

### 14.3. Sửa tỷ giá đã phát hành

Nếu phát hiện rate sai sau khi nhiều giao dịch đã sử dụng, không sửa master rồi cho rằng mọi chứng từ tự động đúng lại. Cần đánh giá:

1. Giao dịch nào đã dùng rate đó?
2. Giao dịch đã nháp, đã ghi sổ, đã thanh toán hay đã khóa kỳ?
3. Chính sách cho phép sửa hồi tố, đảo và ghi lại hay cần bút toán điều chỉnh?
4. Báo cáo, hóa đơn, interface và số dư nào bị ảnh hưởng?
5. Ai phê duyệt và bằng chứng đối soát sau sửa?

## 15. Kiến trúc dữ liệu và giao diện liên quan đến tiền tệ

Trong kiến trúc ERP, tiền tệ và tỷ giá là dữ liệu dùng chung, được nhiều phân hệ tiêu thụ. Cần tránh mỗi module tự duy trì một bảng rate không đồng bộ.

### 15.1. Các đối tượng dữ liệu tối thiểu

| Data object | Trường quan trọng | Owner điển hình |
| --- | --- | --- |
| Currency master | Currency code, decimal places, status, effective date | Finance master data |
| Currency pair/rate type | From/to currency, rate type, quotation convention | Treasury/Finance |
| Exchange rate | Rate value, source, date/time, approval, version | Treasury/rate data owner |
| Legal entity/company code | Entity ID, country, ledger, currency assignment | Corporate Finance/ERP governance |
| Ledger | Ledger ID, accounting basis, currency setup | Finance/ERP configuration owner |
| Transaction document | Original currency, amount, rate ID/date/type, converted amount | Functional owner |
| Open item | Original amount, remaining amount, carrying amount, due date | AP/AR |
| FX valuation result | Valuation date, rate, difference, posting reference | Finance |

### 15.2. Data contract cho một giao dịch ngoại tệ

Một interface hoặc payload tài chính nên giữ tối thiểu:

- Document ID/line ID và legal entity/company code.
- Transaction currency và original amount.
- Local/functional or ledger currency theo thiết kế.
- Rate type, rate date, rate value, quotation direction và rate source/ID.
- Converted amount và rounding precision.
- Accounting date, document date và event timestamp.
- Payment currency/amount nếu khác đồng tiền chứng từ.
- Reference đến invoice/open item và trạng thái đối soát.

Không gửi mỗi số tiền đã quy đổi mà bỏ đồng tiền gốc/tỷ giá. Nếu hệ đích cần tính lại, hai bên phải thống nhất nguồn tỷ giá và ngày áp dụng; nếu chỉ nhận kết quả đã tính, cần giữ metadata đủ để kiểm toán và đối chiếu.

## 16. Di chuyển dữ liệu khi thay ERP hoặc thay chính sách tiền tệ

Di chuyển dữ liệu ngoại tệ đòi hỏi giữ **giá trị gốc, giá trị ghi sổ, tỷ giá và trạng thái công nợ**. Chỉ chuyển số dư VND tổng hợp có thể làm mất khả năng thu/chi theo đồng tiền gốc.

### 16.1. Dữ liệu cần kiểm kê

| Nhóm | Dữ liệu cần chuyển/đối chiếu |
| --- | --- |
| Currency master | Mã tiền, số chữ số, trạng thái sử dụng và mapping |
| Rate master | Rate type, cặp tiền, lịch sử cần thiết, nguồn và ngày hiệu lực |
| Organization/ledger | Pháp nhân, đồng tiền ghi sổ, ledger và group currency |
| Open AP/AR | Số tiền gốc, số còn mở, đồng tiền, tỷ giá gốc, carrying amount, hạn thanh toán |
| Bank/cash | Đồng tiền tài khoản, số dư và giao dịch chưa đối soát |
| Fixed assets/inventory | Giá trị gốc, đồng tiền, giá trị ghi sổ và dữ liệu định giá theo chính sách |
| Historical transactions | Chứng từ, rate reference, bút toán và lịch sử điều chỉnh cần truy xuất |
| Consolidation | Số liệu pháp nhân, tỷ giá quy đổi và chênh lệch hợp nhất còn cần theo dõi |

### 16.2. Đối soát trước và sau nạp

- Số lượng open items theo pháp nhân, tài khoản và đồng tiền.
- Tổng số tiền gốc theo từng đồng tiền.
- Giá trị ghi sổ tương ứng theo ledger.
- Tỷ giá và ngày được lưu trên giao dịch gốc.
- Số dư GL và tổng chi tiết AP/AR.
- Số dư ngân hàng và giao dịch đang đối soát.
- Các khoản đánh giá lại/chênh lệch tỷ giá chưa xử lý.
- Báo cáo hợp nhất và các khoản loại trừ liên công ty.

Nếu đồng tiền chức năng hoặc cấu hình ledger thay đổi, đây không đơn thuần là đổi một trường master. Cần đánh giá lại phương pháp ghi nhận, dữ liệu lịch sử, báo cáo, kiểm soát và yêu cầu của chuẩn mực/chính sách áp dụng; có thể cần phương án chuyển đổi chuyên biệt được Finance phê duyệt.

## 17. Báo cáo và đối soát đa tiền tệ

Các báo cáo cần trả lời được cả **số tiền gốc** và **giá trị ghi sổ/quy đổi**, đồng thời nêu thời điểm và loại tỷ giá.

| Report ID | Báo cáo | Nội dung tối thiểu |
| --- | --- | --- |
| **CUR-01** | Giao dịch ngoại tệ | Document ID, currency, original amount, rate type/date/value, converted amount |
| **CUR-02** | Công nợ theo đồng tiền | Open amount gốc, carrying amount, due date, pháp nhân và đối tác |
| **CUR-03** | Chênh lệch tỷ giá đã thực hiện | Settlement amount, carrying amount, realized gain/loss, phí |
| **CUR-04** | Kết quả đánh giá lại cuối kỳ | Open item, rate cũ/mới, valuation difference, posting reference |
| **CUR-05** | Tỷ giá thiếu/sai/đến muộn | Currency pair, rate type, date, source, trạng thái xử lý |
| **CUR-06** | Đối soát ledger và AP/AR | Tổng chi tiết theo đồng tiền và số dư sổ cái |
| **CUR-07** | Quy đổi hợp nhất | Số liệu pháp nhân, rate type, group currency và chênh lệch translation |

### 17.1. Nguyên tắc đối soát

1. So sánh cùng pháp nhân, ledger, kỳ, đồng tiền và thời điểm chốt.
2. Phân biệt số tiền gốc với giá trị quy đổi; không cộng các đồng tiền khác nhau vào một tổng nếu chưa có currency conversion thống nhất.
3. Đối chiếu số lượng open items, tổng tiền gốc và carrying amount.
4. Kiểm tra rate ID/date/type trên chứng từ với rate master.
5. Đối chiếu bút toán realized/unrealized FX với tài khoản và báo cáo tương ứng.
6. Ghi exception ID, nguyên nhân, owner, quyết định và bằng chứng đóng.

Một báo cáo “tổng công nợ 10 triệu” không có ý nghĩa nếu không biết 10 triệu là VND, USD hay tổng quy đổi; cần hiển thị rõ đồng tiền và thời điểm quy đổi.

## 18. Vai trò và phân quyền quản trị tiền tệ

| Vai trò | Trách nhiệm |
| --- | --- |
| **Group Finance/Consolidation** | Xác nhận group currency, chính sách hợp nhất và báo cáo tập đoàn |
| **Local Finance Controller** | Xác nhận cấu trúc pháp nhân, ledger, đồng tiền ghi sổ và chính sách áp dụng tại pháp nhân |
| **Treasury** | Quản lý nguồn, loại tỷ giá, lịch cập nhật và kiểm soát rate master theo thẩm quyền |
| **AP/AR owner** | Xác nhận cách ghi nhận công nợ, tất toán, phí và chênh lệch tỷ giá trong quy trình |
| **Tax/Legal** | Xác minh yêu cầu thuế/chứng từ/tiền tệ địa phương khi có liên quan |
| **Master Data owner** | Quản trị mã tiền, currency pair, ngày hiệu lực và mapping |
| **ERP Solution Architect/IT** | Thiết kế cấu hình, ledger, interface, quyền, log và kiểm thử kỹ thuật |
| **Đối tác ERP** | Cấu hình/phát triển, tài liệu, test và bàn giao theo SOW |
| **QA/Test lead** | Quản lý ca kiểm thử, expected/actual, evidence và defect |
| **PM/PMO/Sponsor** | Điều phối quyết định, phạm vi, tiến độ, rủi ro và phê duyệt theo thẩm quyền |

### 18.1. Phân tách nhiệm vụ tối thiểu

- Người tạo/sửa tỷ giá không tự phê duyệt rate đó nếu chính sách yêu cầu kiểm soát kép.
- Người lập bút toán không tự duyệt ngoại lệ tài chính ngoài thẩm quyền.
- Người sửa currency master không tự ý thay đổi đồng tiền của pháp nhân đang hoạt động.
- Tài khoản dịch vụ chỉ có quyền đọc/ghi rate theo interface và phạm vi được phê duyệt.
- Mọi thay đổi lịch sử hoặc hiệu lực hồi tố cần lý do, phê duyệt và audit trail.

## 19. Kiểm thử cấu hình tiền tệ và tỷ giá

Không chỉ kiểm tra một giao dịch USD quy đổi đúng. Cần bao phủ cấp tổ chức, rate master, phép tính, kế toán, tích hợp và báo cáo.

### 19.1. Ma trận SIT/UAT mẫu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **CUR-T01** | Tạo hóa đơn USD ở pháp nhân ghi sổ VND | Giữ số tiền USD, rate/date/type và giá trị VND đúng |
| **CUR-T02** | Rate thiếu ở ngày ghi nhận | Cảnh báo/chặn hoặc fallback đúng policy; không tự dùng rate không được phép |
| **CUR-T03** | Rate có chiều yết giá ngược | Hệ thống tính đúng theo convention; không nhân/chia sai |
| **CUR-T04** | Rate thay đổi giữa ngày chứng từ và ngày hạch toán | Chọn đúng date field theo nghiệp vụ được duyệt |
| **CUR-T05** | Nhiều dòng có số lẻ và làm tròn | Kết quả dòng/tổng khớp quy tắc và sai số được xử lý |
| **CUR-T06** | Thanh toán một phần công nợ ngoại tệ | Số gốc còn mở và chênh lệch phần đã thanh toán đúng |
| **CUR-T07** | Thanh toán toàn phần ở tỷ giá khác | Công nợ đóng; realized FX và phí được ghi đúng |
| **CUR-T08** | Đánh giá lại open item cuối kỳ | Chọn đúng rate, phạm vi, bút toán và quy tắc đảo |
| **CUR-T09** | Giao dịch liên công ty giữa hai pháp nhân khác currency | Hai phía ghép được theo ID, số gốc và chênh lệch được đối chiếu |
| **CUR-T10** | Quy đổi báo cáo tập đoàn | Đúng rate type, kỳ, pháp nhân và chênh lệch translation theo policy |
| **CUR-T11** | Nạp rate trùng hoặc sửa rate lịch sử | Bị chặn/đưa duyệt; lịch sử và người sửa được lưu |
| **CUR-T12** | Migration open AP/AR ngoại tệ | Số gốc, số ghi sổ, rate, due date và tổng GL/AP/AR khớp |
| **CUR-T13** | Người dùng không có quyền thay rate hoặc đổi currency pháp nhân | Bị từ chối và có log |
| **CUR-T14** | Báo cáo ngoại tệ và ledger tại cùng mốc chốt | Số tiền gốc, quy đổi, FX difference và số dư đối chiếu được |

### 19.2. Bằng chứng nghiệm thu

Mỗi ca cần có:

- Requirement ID và policy ID liên quan.
- Pháp nhân, ledger, đồng tiền, phiên bản cấu hình.
- Input, rate ID, rate type, rate date, quotation direction.
- Expected và actual, gồm số gốc, số quy đổi, bút toán.
- Ảnh/chứng từ, log, export, báo cáo và reconciliation result.
- Người chạy, người xác nhận nghiệp vụ và người phê duyệt.
- Defect/exception và kết quả kiểm thử lại.

**Pass** chỉ khi kết quả khớp tiêu chí đã ký và có đủ bằng chứng. Nếu rate source chưa sẵn sàng hoặc policy chưa được xác nhận, ghi Blocked/Unverified thay vì đánh dấu đạt.

## 20. Kết nối với cutover và vận hành

Trước cutover, nhóm dự án phải kiểm tra:

1. Currency master và currency assignment của từng pháp nhân/ledger đã được phê duyệt.
2. Rate type, nguồn, chiều yết giá và lịch cập nhật đã được cấu hình.
3. Open AP/AR ngoại tệ và số dư ngân hàng đã được nạp/đối soát.
4. Các khoản đánh giá lại chưa xử lý và bút toán FX còn mở đã có phương án.
5. Interface với ngân hàng, dịch vụ hóa đơn, Treasury và data platform đã kiểm thử.
6. Quyền tạo/sửa/duyệt rate, bút toán và ngoại lệ được cấp đúng.
7. Báo cáo CUR-01..CUR-07 có thể dùng để giám sát sau mở.
8. Runbook có cách xử lý thiếu rate, rate sai, thanh toán lệch, kỳ đã khóa và điều chỉnh hồi tố.

### 20.1. Hypercare

Trong giai đoạn hỗ trợ sau go-live, theo dõi:

- Giao dịch bị chặn do thiếu tỷ giá hoặc currency pair.
- Tỷ giá đến muộn hoặc sai chiều.
- Chênh lệch giữa số gốc và giá trị quy đổi.
- Công nợ ngoại tệ còn mở và thanh toán một phần.
- Bút toán revaluation và realized FX.
- Sai lệch giữa AP/AR subledger và GL.
- Sai lệch giữa báo cáo pháp nhân và báo cáo tập đoàn.

Mỗi cảnh báo cần owner, thời hạn, cách kiểm tra rate ID và giao dịch nguồn. Không chỉnh tỷ giá hoặc bút toán trực tiếp chỉ để làm số báo cáo khớp mà thiếu quy trình phê duyệt.

## 21. Bài tập thực hành độc lập

**Bối cảnh giả định:** Pháp nhân VN01 có đồng tiền ghi sổ VND và lập công nợ nhà cung cấp bằng EUR. Chính sách của bài tập quy định:

- Hóa đơn nhà cung cấp: **8.000 EUR**.
- Tỷ giá ghi nhận mô phỏng: **27.000 VND/EUR**.
- Cuối kỳ, khoản phải trả còn mở được đánh giá theo tỷ giá mô phỏng **27.200 VND/EUR**.
- Kỳ sau, doanh nghiệp thanh toán đủ 8.000 EUR theo tỷ giá mô phỏng **27.300 VND/EUR**.
- Không có thuế, phí ngân hàng, chiết khấu hoặc thanh toán từng phần.
- Để tự đối chiếu, giả định doanh nghiệp đảo bút toán đánh giá lại ở đầu kỳ kế tiếp rồi ghi nhận khoản chênh lệch khi tất toán theo quy trình được Finance phê duyệt.

**Nhiệm vụ:**

1. Tính giá trị ghi sổ ban đầu bằng VND.
2. Tính giá trị phải trả sau đánh giá cuối kỳ và chênh lệch chưa thực hiện.
3. Tính số tiền VND tương đương khi thanh toán và chênh lệch tổng so với giá trị ban đầu.
4. Xác định những trường dữ liệu ERP phải giữ để truy vết phép tính.
5. Nêu ít nhất bốn test case cần có trước khi go-live.

### 21.1. Gợi ý tự đối chiếu

**Ghi nhận ban đầu:**

\[
8.000\times27.000=\mathbf{216.000.000\ VND}
\]

**Đánh giá lại cuối kỳ:**

\[
8.000\times27.200=217.600.000\ \text{VND}
\]

\[
217.600.000-216.000.000
=\mathbf{1.600.000\ VND}
\]

Theo giả định, khoản phải trả quy đổi tăng 1.600.000 VND là chênh lệch bất lợi cho bên phải trả; bút toán và cách trình bày phải theo policy đã xác nhận.

**Thanh toán:**

\[
8.000\times27.300=218.400.000\ \text{VND}
\]

\[
218.400.000-216.000.000
=\mathbf{2.400.000\ VND}
\]

Theo mô hình giả định có đảo bút toán revaluation, tổng chênh lệch so với giá trị ghi nhận ban đầu là 2.400.000 VND. Kỳ sau cần xem cả khoản đảo 1.600.000 và khoản realized FX theo cách ERP xử lý, không ghi nhận chênh lệch hai lần.

**Dữ liệu cần lưu:** vendor invoice ID, legal entity/company code, ledger, transaction currency EUR, original amount 8.000, rate type/date/source/quotation, rate 27.000/27.200/27.300 theo từng sự kiện, local amount, open amount, accounting date, valuation run ID, payment ID, posting reference và trạng thái đối soát.

**Test case gợi ý:** tạo hóa đơn EUR; đánh giá lại cuối kỳ; đảo bút toán ở kỳ sau; thanh toán đủ và đóng công nợ; kiểm tra quyền sửa tỷ giá; đối soát AP với GL và báo cáo FX. Tất cả dùng bộ rate mô phỏng đã ký trong bài, không coi là tỷ giá thực tế.

## 22. Sai lầm thường gặp khi thiết kế tiền tệ và tỷ giá

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng đồng tiền quốc gia làm functional currency mà không phân tích | Cấu hình kế toán có thể sai bản chất | Finance xác nhận theo khuôn khổ áp dụng |
| Gộp transaction, local và group currency | Mất số tiền gốc hoặc báo cáo quy đổi sai | Phân biệt từng vai trò và lưu metadata |
| Gán currency ở cấp chi nhánh thay vì pháp nhân mà không có căn cứ | Sai ledger và phạm vi báo cáo | Chốt legal entity/company code trước |
| Dùng một tỷ giá cho mọi nghiệp vụ | Sai ngày và sai mục đích quy đổi | Rate type/date theo event và policy |
| Không ghi rõ chiều yết giá | Nhân/chia ngược, giá trị sai lớn | Ghi base/quote và kiểm tra cặp tiền |
| Lấy ngày tạo chứng từ làm ngày tỷ giá cho mọi giao dịch | Không phản ánh quy tắc kế toán/thuế đã duyệt | Chốt date field theo loại nghiệp vụ |
| Chỉ lưu số tiền nội tệ | Không truy vết số dư ngoại tệ và chênh lệch | Lưu amount gốc, rate, local amount |
| Không thống nhất làm tròn | Lệch giữa dòng, hóa đơn, sổ và API | Chốt precision, method và level |
| Đánh giá lại tất cả tài khoản có số dư ngoại tệ | Bút toán sai phạm vi | Finance xác định khoản mục được đánh giá |
| Gộp FX giao dịch và translation adjustment | Báo cáo sai bản chất | Tách loại chênh lệch và nơi trình bày |
| Sửa tỷ giá lịch sử không có audit | Không tái lập được giao dịch đã ghi sổ | Versioning, approval, impact analysis |
| Chuyển số dư tổng mà bỏ open items | Không thu/chi được theo đồng tiền gốc | Migrate chi tiết và đối soát AP/AR |
| Không thử giao dịch liên công ty | Hai phía lệch tiền và không loại trừ được | Test ID, currency pair, rate và consolidation |
| Coi report hiển thị đúng là đủ | Số liệu có thể sai nguồn hoặc sai thời điểm | Đối chiếu chứng từ, ledger, subledger và rate ID |

## 23. Checklist phê duyệt thiết kế tiền tệ và tỷ giá

- [ ] Danh sách pháp nhân, company code, ledger và phạm vi hợp nhất đã được xác nhận.
- [ ] Functional currency, local/company-code currency và group/reporting currency được phân biệt rõ.
- [ ] Đồng tiền giao dịch, thanh toán, ngân hàng và báo cáo riêng được định nghĩa.
- [ ] Currency master, số chữ số thập phân và trạng thái sử dụng đã được duyệt.
- [ ] Currency pair, chiều yết giá và direct/indirect quotation được xác định.
- [ ] Rate type, nguồn, ngày hiệu lực, timezone và fallback được phê duyệt.
- [ ] Quy tắc chọn ngày tỷ giá cho đơn hàng, hóa đơn, hạch toán, thanh toán, đánh giá lại và hợp nhất đã rõ.
- [ ] Quy tắc quy đổi, cross rate, precision, rounding method và rounding level được tài liệu hóa.
- [ ] Số tiền gốc, tỷ giá, rate ID/date/type và giá trị ghi sổ được lưu để truy vết.
- [ ] Tài khoản và phương pháp xử lý realized/unrealized FX đã được Finance duyệt.
- [ ] Quy trình đánh giá lại cuối kỳ, đảo bút toán và xử lý kỳ đã khóa đã được kiểm chứng.
- [ ] Giao dịch liên công ty và quy đổi hợp nhất có mapping, ID và tiêu chí đối soát.
- [ ] Yêu cầu thuế/hóa đơn/tiền tệ địa phương đã được chuyên gia xác nhận theo phạm vi và hiệu lực.
- [ ] Quyền tạo, sửa, phê duyệt và phát hành tỷ giá được phân tách phù hợp.
- [ ] Interface tỷ giá, ngân hàng, hóa đơn và data platform có data contract và monitoring.
- [ ] Migration giữ chi tiết open AP/AR, số dư ngoại tệ, rate reference và lịch sử cần thiết.
- [ ] Báo cáo giao dịch, công nợ, FX, revaluation và consolidation đối chiếu được với sổ.
- [ ] SIT/UAT có ca tỷ giá thiếu, sai chiều, sai ngày, rounding, partial/full settlement, revaluation và retry.
- [ ] Có cutover runbook, đối soát đầu kỳ, hypercare owner và quy trình sửa sai được phê duyệt.

**Kết quả mong đợi:** Thiết kế tiền tệ và tỷ giá đạt chất lượng khi doanh nghiệp xác định được **pháp nhân/ledger nào dùng đồng tiền nào, giao dịch giữ giá trị gốc ra sao, tỷ giá nào áp dụng cho từng sự kiện, chênh lệch được hạch toán thế nào và báo cáo được đối soát bằng dữ liệu nào**. Khi chính sách đã được Finance và các chủ thể liên quan xác nhận, ERP có thể cấu hình, kiểm thử và vận hành nhất quán qua các pháp nhân, quy trình và wave triển khai.
