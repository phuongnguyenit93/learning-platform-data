# Tài sản cố định cùng nguyên giá, hao mòn và giá trị còn lại

## 1. Vai trò của dữ liệu tài sản cố định khi chuyển kỳ

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lựa chọn giải pháp, khảo sát chênh lệch, thiết kế quy trình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Chuyển dữ liệu tài sản cố định là một phần quan trọng của chuyển đổi tài chính: doanh nghiệp phải đưa được danh mục tài sản, nguyên giá, hao mòn lũy kế, giá trị còn lại và thông tin tính khấu hao sang hệ thống mới, đồng thời bảo đảm số dư sổ tài sản khớp với sổ cái.

Một dòng tài sản trên bảng cân đối thường trình bày giá trị còn lại. Trong sổ tài sản, giá trị này được hình thành từ nguyên giá và các khoản điều chỉnh như hao mòn lũy kế, suy giảm giá trị hoặc đánh giá lại theo chính sách kế toán áp dụng. Vì vậy, khi chuyển dữ liệu, không được xem nguyên giá, hao mòn lũy kế và giá trị còn lại là ba số dư độc lập để cùng ghi vào sổ cái.

Bài học tập trung vào:
- Phân biệt nguyên giá, hao mòn lũy kế và giá trị còn lại.
- Cấu trúc sổ tài sản và các thuộc tính cần di chuyển.
- Xác định thời điểm chốt, số dư đầu kỳ và lịch sử khấu hao.
- Lựa chọn cách nạp dữ liệu chi tiết tài sản và số dư sổ cái.
- Đối chiếu sổ tài sản với tài khoản nguyên giá, hao mòn và chi phí khấu hao.
- Kiểm thử, cutover, xử lý sai lệch và ký xác nhận nghiệp vụ.

Sau bài này, người học có thể lập mapping tài sản cũ sang mã đích, chuẩn bị số dư mở, tính lại giá trị còn lại, thiết kế đối soát và chứng minh không phát sinh ghi trùng khi chuyển đổi.

**Lưu ý:** Tên trường, phương pháp khấu hao, kỳ ghi nhận, cách xử lý đánh giá lại và yêu cầu báo cáo phụ thuộc ERP, chuẩn mực/chế độ kế toán, chính sách doanh nghiệp và từng sổ kế toán. Các ví dụ minh họa không thay thế quyết định của Finance/Asset Accounting Owner.

## 2. Phân biệt nguyên giá, hao mòn lũy kế và giá trị còn lại

### 2.1. Nguyên giá (gross carrying cost)

Nguyên giá là giá trị được ghi nhận ban đầu của tài sản theo chính sách kế toán áp dụng, sau khi xác định các khoản chi phí đủ điều kiện ghi nhận vào tài sản. Tùy loại tài sản và quy định, nguyên giá có thể bao gồm giá mua, chi phí đưa tài sản đến địa điểm và trạng thái sẵn sàng sử dụng, chi phí lắp đặt hoặc các khoản trực tiếp liên quan được vốn hóa.

Không tự động cộng mọi chi phí mua sắm vào nguyên giá. Thuế được khấu trừ, chi phí đào tạo, vận hành ban đầu, sửa chữa thường xuyên hoặc chi phí quản lý chung có thể phải hạch toán theo cách khác. Finance cần xác nhận khoản nào được vốn hóa và ngày bắt đầu ghi nhận.

### 2.2. Hao mòn/khấu hao lũy kế (accumulated depreciation)

Hao mòn hoặc khấu hao lũy kế là tổng phần giá trị đã phân bổ vào các kỳ trước theo phương pháp và thời gian sử dụng được duyệt. Trong sổ cái, tài khoản hao mòn lũy kế thường là tài khoản điều chỉnh giảm tài sản (contra-asset) có số dư Có. Trong sổ chi tiết, giá trị này được theo dõi theo từng mã tài sản và từng sổ/area tương ứng.

Cần phân biệt:
- **Depreciation expense:** chi phí khấu hao của một kỳ.
- **Accumulated depreciation:** tổng khấu hao đã ghi nhận đến ngày chốt.
- **Depreciation for current period:** khấu hao phát sinh trong kỳ hiện tại.
- **Depreciation posted:** số đã được ghi sổ; có thể khác số tính toán nếu còn giao dịch chưa post.

Không cộng chi phí khấu hao kỳ hiện tại vào số lũy kế hai lần. Nếu khấu hao tháng cuối đã được tính nhưng chưa post tại thời điểm chốt, phải quyết định xử lý theo cut-off và chính sách chuyển đổi.

### 2.3. Giá trị còn lại (net book value / carrying amount)

Trong trường hợp cơ bản không có suy giảm giá trị hoặc đánh giá lại, công thức là:

\[
\text{Giá trị còn lại} = \text{Nguyên giá} - \text{Hao mòn lũy kế}
\]

Nếu có impairment, revaluation hoặc điều chỉnh khác, phải dùng công thức theo sổ và chính sách áp dụng. Giá trị còn lại không đồng nghĩa với giá trị thị trường, giá bán ước tính hoặc giá trị có thể thu hồi.

### 2.4. Ví dụ đơn giản

Một tài sản có nguyên giá 120 triệu VND và hao mòn lũy kế 30 triệu VND tại ngày chốt:

| Chỉ tiêu | Giá trị |
|---|---:|
| Nguyên giá | 120 triệu VND |
| Hao mòn lũy kế | 30 triệu VND |
| Giá trị còn lại | **90 triệu VND** |

Kiểm tra: 120 − 30 = 90. Sổ chi tiết tài sản có thể hiển thị cả ba giá trị; sổ cái ghi nguyên giá 120 ở tài khoản tài sản và hao mòn lũy kế 30 ở tài khoản điều chỉnh giảm. Không ghi thêm 90 vào sổ cái chỉ vì báo cáo tài sản trình bày giá trị còn lại 90.

## 3. Tài sản cố định trong hệ thống ERP

Một tài sản không chỉ là một con số trên tài khoản GL. ERP thường quản lý tài sản theo master record, các giao dịch hình thành giá trị và một hoặc nhiều sổ/area khấu hao.

### 3.1. Các thành phần dữ liệu

| Thành phần | Mục đích | Ví dụ |
|---|---|---|
| Asset master | Danh tính và thuộc tính tài sản. | Máy CNC, xe nâng, tòa nhà. |
| Asset class | Phân loại và quyết định quy tắc tài khoản/khấu hao. | Nhà xưởng, máy móc, phương tiện. |
| Acquisition/capitalization | Giao dịch hình thành nguyên giá. | Mua, tự xây dựng, điều chuyển. |
| Depreciation area/book | Theo dõi giá trị theo mục đích báo cáo. | Sổ pháp định, sổ tập đoàn, sổ thuế nếu áp dụng. |
| Depreciation terms | Tham số tính khấu hao. | Phương pháp, thời gian sử dụng, ngày bắt đầu. |
| Value fields | Nguyên giá, khấu hao, suy giảm, đánh giá lại. | Gross cost, accumulated depreciation, NBV. |
| Assignment | Trách nhiệm và vị trí quản lý. | Cost center, plant, location, custodian. |
| Transaction history | Lịch sử tăng, giảm, điều chuyển và khấu hao. | Acquisition, transfer, retirement, depreciation run. |

### 3.2. Asset subledger và General Ledger

**Asset subledger** lưu chi tiết theo từng tài sản hoặc thành phần tài sản. **General Ledger (GL)** tổng hợp giá trị theo tài khoản và các chiều kế toán. Quan hệ giữa hai sổ cần được thiết kế rõ:

- Tổng nguyên giá sổ tài sản theo company code/ledger phải khớp tài khoản nguyên giá tương ứng trong GL.
- Tổng hao mòn lũy kế theo sổ/area phải khớp tài khoản hao mòn tương ứng.
- Giá trị còn lại là chỉ tiêu tính/hiển thị từ các thành phần giá trị, không phải một số dư bổ sung để post lần nữa.
- Chi phí khấu hao kỳ phải khớp bút toán chi phí và hao mòn được post theo cùng phạm vi.
- Tài sản dở dang (CIP/AuC) có thể theo dõi và kết chuyển theo quy trình riêng.

Nếu ERP tự động sinh bút toán GL từ dữ liệu tài sản, cần xác định rõ cơ chế tích hợp để không đồng thời nạp một journal tổng vào GL và nạp lại cùng giá trị qua asset subledger.

## 4. Xác định phạm vi chuyển đổi tài sản

Trước khi trích xuất, phải thống nhất tài sản nào được đưa vào hệ thống đích, theo pháp nhân, sổ, ngày chốt và trạng thái.

### 4.1. Phạm vi tổ chức

Xác định:
- Legal Entity/Company Code sở hữu tài sản.
- Ledger và depreciation area cần chuyển.
- Asset class và nhóm tài sản.
- Plant, location, cost center, profit center hoặc project.
- Đơn vị tiền tệ và quy tắc chuyển đổi nếu có nhiều currency.
- Tài sản đang sử dụng, tạm ngừng, chờ thanh lý, đang xây dựng hoặc đã thanh lý.
- Tài sản thuê, tài sản của bên thứ ba hoặc tài sản ký gửi có thuộc sổ tài sản hay không.

Không đưa một tài sản vào hai pháp nhân hoặc hai sổ chỉ vì nó được sử dụng ở nhiều địa điểm. Nếu có thay đổi quyền sở hữu hoặc điều chuyển liên công ty, phải xác định giao dịch và thời điểm chuyển theo chính sách.

### 4.2. Ngày chốt và cut-off

Ngày chốt là mốc mà số liệu nguồn được xác định để nạp hoặc đối chiếu. Cần ghi rõ:
- Ngày và giờ chốt nguồn.
- Múi giờ và quy tắc giao dịch phát sinh đúng thời điểm cut-off.
- Kỳ tài chính và kỳ khấu hao đã đóng/mở.
- Giao dịch mua, tăng nguyên giá, điều chuyển, thanh lý hoặc khấu hao đang chờ post.
- Các giao dịch phát sinh sau cut-off nhưng trước go-live sẽ được xử lý ở đâu.
- Cách đối chiếu giao dịch đến muộn và điều chỉnh sau chuyển đổi.

Không dùng ngày chạy migration thay cho ngày hiệu lực số dư. Mọi số dư mở phải gắn với ngày chốt được Finance phê duyệt.

### 4.3. Tài sản cần chuyển và tài sản không còn số dư

Cần quyết định có chuyển lịch sử các tài sản đã thanh lý hay không. Tài sản đã hết giá trị nhưng vẫn đang sử dụng có thể cần giữ master và thông tin kiểm soát. Tài sản đã thanh lý trước ngày chốt thường không tạo số dư mở, nhưng lịch sử có thể cần lưu để kiểm toán, bảo hành hoặc truy xuất.

## 5. Cấu trúc asset master cần chuẩn bị

Một asset master tối thiểu cần đủ dữ liệu để nhận diện, phân loại, quản lý và tiếp tục tính khấu hao sau go-live.

| Nhóm trường | Trường điển hình | Kiểm tra |
|---|---|---|
| Nhận diện | Legacy Asset ID, Target Asset ID, description, tag/serial. | Duy nhất, mapping có truy vết. |
| Tổ chức | Company code, asset class, plant, location. | Tồn tại và assignment hợp lệ. |
| Phân loại | Main asset, subnumber/component, asset category. | Không trùng hoặc gộp sai tài sản. |
| Ngày | Acquisition date, capitalization date, in-service date. | Đúng ý nghĩa và thứ tự ngày. |
| Nguyên giá | Historical cost, acquisition value, currency. | Khớp chứng từ và GL. |
| Khấu hao | Method/key, useful life, start date, remaining life. | Phù hợp policy và lịch sử. |
| Giá trị | Accumulated depreciation, impairment, revaluation, NBV. | Khớp sổ nguồn tại ngày chốt. |
| Phân bổ | Cost center, profit center, project, business area. | Mapping tổ chức đích. |
| Quản lý | Custodian, location, status, responsible department. | Có owner và vị trí. |
| Kiểm soát | Source system, source ID, migration batch, evidence. | Truy vết và audit. |

Không phải ERP nào cũng dùng cùng trường hoặc cùng tên. Mapping phải theo data model sản phẩm đích và tài liệu triển khai được duyệt.

## 6. Ngày mua, ngày vốn hóa và ngày đưa vào sử dụng

Các ngày này có thể khác nhau và ảnh hưởng đến khấu hao.

- **Acquisition date:** ngày mua/nhận quyền sở hữu theo chứng từ và chính sách.
- **Capitalization date:** ngày ghi nhận tài sản vào sổ tài sản.
- **In-service/available-for-use date:** ngày tài sản sẵn sàng sử dụng theo tiêu chí áp dụng.
- **Depreciation start date:** ngày bắt đầu tính khấu hao theo chính sách và cấu hình.
- **Posting date:** ngày ghi sổ giao dịch vào kỳ kế toán.

Không tự suy ra depreciation start date chỉ từ ngày hóa đơn. Một máy móc có thể mua trong tháng 3, lắp đặt trong tháng 4 và chỉ sẵn sàng sử dụng trong tháng 5. Ngày bắt đầu khấu hao phụ thuộc chuẩn mực, policy và cấu hình ERP đã phê duyệt.

Khi chuyển đổi, phải giữ nguyên các ngày nguồn có ý nghĩa, mapping sang trường đích và ghi rõ ngày nào được dùng để tính khấu hao tiếp tục. Nếu ngày nguồn thiếu hoặc mâu thuẫn, đưa vào exception; không tự chọn ngày thuận tiện để cân sổ.

## 7. Asset class, component và đơn vị quản lý tài sản

### 7.1. Asset class

Asset class thường quyết định cách đánh số, tài khoản nguyên giá, tài khoản hao mòn, phương pháp khấu hao mặc định và một số trường bắt buộc. Khi mapping class cũ sang class đích, không chỉ so tên gọi; cần so:
- Bản chất tài sản và policy kế toán.
- Tài khoản nguyên giá và hao mòn.
- Depreciation key/method và useful life mặc định.
- Yêu cầu theo dõi location, custodian, serial.
- Cách xử lý thanh lý, điều chuyển và impairment.

### 7.2. Componentization

Một tài sản lớn có thể gồm nhiều thành phần có thời gian sử dụng hoặc phương pháp khấu hao khác nhau. Ví dụ, một tòa nhà có kết cấu, thang máy và hệ thống điều hòa. Nếu policy yêu cầu theo dõi thành phần riêng, cần xác định asset main number và subnumber/component, giá trị và lịch khấu hao riêng.

Không gộp nhiều component thành một tài sản chỉ để giảm số dòng migration nếu việc gộp làm mất khả năng khấu hao hoặc kiểm soát. Ngược lại, không tách nhỏ không cần thiết nếu nguồn và policy không yêu cầu.

### 7.3. Asset ID và mapping

Giữ legacy asset ID như external reference. Target asset ID phải duy nhất theo quy tắc hệ thống đích. Bảng mapping cần có:
- Legacy ID và target ID.
- Company code và asset class nguồn/đích.
- Component/subnumber.
- Trạng thái mapping: matched, transformed, split, merged, excluded hoặc exception.
- Lý do chuyển đổi và người phê duyệt.
- Batch/run ID để truy vết.

Không dùng mô tả tài sản hoặc số serial làm khóa duy nhất nếu chúng có thể trùng hoặc thay đổi.

## 8. Phương pháp khấu hao và tham số tiếp tục

ERP cần biết cách tính khấu hao trong các kỳ sau chuyển đổi. Nạp nguyên giá và hao mòn mà không nạp tham số khấu hao có thể khiến hệ thống tính sai kỳ tiếp theo.

### 8.1. Tham số cần xác nhận

- Depreciation method/key.
- Useful life ban đầu và thời gian sử dụng còn lại.
- Residual/scrap value nếu áp dụng.
- Depreciation start date.
- Depreciation convention và calendar.
- Period control, frequency và posting schedule.
- Depreciation area/book và currency.
- Cost center hoặc dimension nhận chi phí.
- Cách xử lý asset fully depreciated but still in use.
- Quy tắc dừng, tạm ngừng hoặc tiếp tục khấu hao.

### 8.2. Phương pháp đường thẳng

Với phương pháp đường thẳng đơn giản, giá trị khấu hao mỗi kỳ thường được xác định từ giá trị phải khấu hao chia cho số kỳ sử dụng, theo convention và policy đã chọn:

\[
\text{Giá trị phải khấu hao} = \text{Nguyên giá} - \text{Giá trị thu hồi}
\]

\[
\text{Khấu hao kỳ} = \frac{\text{Giá trị phải khấu hao}}{\text{Số kỳ sử dụng}}
\]

Công thức trên chỉ là mô hình khái niệm. ERP có thể xử lý theo ngày, tháng, convention, thay đổi estimate, impairment hoặc revaluation. Không áp dụng một công thức giản lược nếu policy yêu cầu cách tính khác.

### 8.3. Thời gian sử dụng còn lại

Nếu tài sản đã sử dụng một phần, phải xác định remaining useful life tại ngày chốt. Không mặc định lấy useful life ban đầu trừ số năm lịch nếu tài sản từng tạm ngừng, thay đổi estimate, component hóa hoặc có điều chỉnh. Cần đối chiếu lịch sử nguồn và policy.

Nếu hệ thống đích tính khấu hao tiếp tục từ accumulated depreciation và remaining life, phải kiểm thử các kỳ đầu sau migration để tránh:
- Tính lại khấu hao đã ghi nhận.
- Bỏ sót khấu hao chưa ghi nhận theo cut-off.
- Dùng sai depreciation start date.
- Tính vượt giá trị phải khấu hao.
- Làm tròn khiến tổng giá trị cuối đời không khớp.

## 9. Sổ khấu hao và nhiều cơ sở báo cáo

Một doanh nghiệp có thể cần nhiều cách đo lường tài sản cho các mục đích báo cáo khác nhau. ERP có thể hỗ trợ nhiều depreciation area/book, ví dụ sổ pháp định, sổ tập đoàn hoặc sổ thuế nếu phù hợp.

### 9.1. Không trộn các sổ

Mỗi area/book có thể có:
- Nguyên giá hoặc cơ sở giá trị riêng.
- Hao mòn lũy kế riêng.
- Phương pháp và thời gian sử dụng riêng.
- Currency và quy tắc quy đổi.
- Ngày bắt đầu và lịch khấu hao.
- Tài khoản hoặc ledger nhận bút toán.

Không cộng số dư của các area thành một giá trị tổng nếu chúng là các cách đo lường thay thế cho cùng tài sản. Phải xác định area nào tích hợp với ledger nào và báo cáo nào dùng area nào.

### 9.2. Mapping giữa sổ nguồn và sổ đích

| Nguồn | Đích | Kiểm soát |
|---|---|---|
| Book statutory | Depreciation area statutory | Khớp số dư và policy địa phương. |
| Group book | Group depreciation area | Khớp policy tập đoàn. |
| Tax book | Tax area/book nếu có | Không trộn với statutory nếu khác cơ sở. |
| Currency nguồn | Currency area đích | Tỷ giá, ngày quy đổi và rounding. |

Các tên trên là ví dụ khái niệm. Cần xác minh ERP hỗ trợ mô hình book/area và ledger cụ thể như thế nào.

## 10. Xử lý tăng nguyên giá, giảm giá trị và giao dịch lịch sử

Số dư mở không chỉ là một con số tổng. Cần biết giá trị đến từ giao dịch nào và cách các giao dịch đó được thể hiện ở hệ thống đích.

### 10.1. Các loại biến động

- Acquisition/capitalization.
- Subsequent capitalization/improvement.
- Transfer giữa asset hoặc organization.
- Depreciation.
- Impairment/write-down.
- Revaluation theo policy.
- Retirement/disposal/scrap.
- Reversal hoặc correction.
- CIP settlement/capitalization.

### 10.2. Chọn mức lịch sử cần chuyển

Tùy yêu cầu, doanh nghiệp có thể:
- Chỉ chuyển số dư mở và các tham số cần tính khấu hao tương lai.
- Chuyển thêm giao dịch năm hiện tại để báo cáo kỳ và đối chiếu.
- Chuyển lịch sử chi tiết dài hơn khi cần kiểm toán, truy xuất hoặc tính lại.

Quyết định phải xét khả năng ERP, yêu cầu báo cáo, kỳ đã khóa, thời hạn lưu trữ và chi phí migration. Nếu không chuyển toàn bộ lịch sử, phải giữ kho lưu trữ nguồn hoặc báo cáo truy xuất để người dùng có thể kiểm tra giao dịch cũ.

### 10.3. Tránh tính hai lần

Nếu nạp nguyên giá lịch sử và hao mòn lũy kế đến ngày chốt, không nạp thêm từng giao dịch lịch sử vào cùng sổ như thể chúng chưa được phản ánh. Ngược lại, nếu chọn chuyển toàn bộ giao dịch, cần để hệ thống đích tự tổng hợp số dư theo cơ chế đã thử nghiệm và so với số nguồn. Không trộn hai chiến lược trong cùng phạm vi tài sản.

## 11. Tài sản dở dang và tài sản đã khấu hao hết

### 11.1. Construction in Progress (CIP/AuC)

Tài sản dở dang chưa sẵn sàng sử dụng thường được quản lý riêng, có thể tập hợp chi phí theo dự án, lệnh đầu tư hoặc mã CIP. Khi đủ điều kiện, giá trị được kết chuyển sang tài sản hoàn thành theo quy trình.

Khi chuyển đổi cần xác định:
- Số dư CIP theo dự án/đối tượng.
- Chi phí đã vốn hóa và chứng từ hỗ trợ.
- Cam kết hoặc chi phí chưa ghi nhận.
- Điều kiện nghiệm thu/sẵn sàng sử dụng.
- Quy tắc settlement và target asset.
- Không bắt đầu khấu hao khi tài sản chưa đủ điều kiện theo policy.

### 11.2. Tài sản đã khấu hao hết nhưng vẫn sử dụng

Tài sản có accumulated depreciation bằng depreciable amount và NBV bằng 0 vẫn có thể đang hoạt động. Cần giữ asset master, vị trí, người quản lý, serial/tag và trạng thái sử dụng nếu doanh nghiệp cần kiểm soát. Không loại khỏi danh mục chỉ vì giá trị còn lại bằng 0.

### 11.3. Tài sản chờ thanh lý hoặc đã thanh lý

Tài sản chờ thanh lý cần trạng thái và owner rõ, tránh tiếp tục khấu hao hoặc bị điều chuyển ngoài ý muốn. Tài sản đã thanh lý trước ngày chốt thường không có số dư mở; lịch sử thanh lý và bằng chứng có thể được lưu ngoài hệ thống mới theo retention policy.

## 12. Chuẩn hóa và làm sạch dữ liệu nguồn

Chất lượng migration phụ thuộc vào dữ liệu nguồn. Trước khi mapping, cần profile:
- Asset ID trùng hoặc thiếu.
- Asset class không còn dùng hoặc không có mapping.
- Ngày mua, ngày vốn hóa, ngày bắt đầu khấu hao mâu thuẫn.
- Nguyên giá, hao mòn lũy kế hoặc NBV âm/bất thường.
- Tài sản NBV bằng 0 nhưng vẫn sử dụng.
- Thiếu location, cost center, custodian hoặc serial.
- Currency và depreciation area không rõ.
- Tài sản đã thanh lý nhưng vẫn còn số dư.
- Sổ chi tiết không khớp tài khoản GL.
- Giao dịch tăng/giảm chưa post tại ngày chốt.

Mỗi lỗi cần phân loại:
- Có thể tự động chuẩn hóa theo rule được duyệt.
- Cần chủ tài sản hoặc kế toán xác minh.
- Cần điều chỉnh tại nguồn trước migration.
- Chấp nhận lưu trong exception log nhưng không được nạp nếu thiếu điều kiện bắt buộc.

Không tự sửa số liệu chỉ để làm cho tổng sổ khớp. Mọi điều chỉnh phải có nguồn, lý do, người phê duyệt và audit trail.

## 13. Mapping tài sản nguồn sang hệ thống đích

Mapping là bước nối danh tính và thuộc tính tài sản giữa hai hệ thống. Cần tách mapping master khỏi mapping tài khoản và mapping giá trị.

### 13.1. Mapping master

| Nguồn | Đích | Kiểm soát |
|---|---|---|
| Legacy asset ID | Target asset ID/external ID | Duy nhất, giữ liên kết. |
| Asset class | Asset class đích | Tương đương policy và account determination. |
| Company/entity | Company code | Quyền sở hữu hợp lệ. |
| Location/plant | Plant/location đích | Có trong master tổ chức. |
| Cost center | Cost center đích | Hiệu lực tại ngày chốt. |
| Depreciation key | Depreciation key đích | Tương đương cách tính đã duyệt. |
| Useful life/remaining life | Tham số đích | Đối chiếu ngày và số kỳ. |
| Depreciation area | Area/book đích | Đúng mục đích báo cáo. |

### 13.2. Mapping tài khoản

Xác định tài khoản:
- Asset acquisition/cost.
- Accumulated depreciation.
- Depreciation expense.
- Impairment/revaluation nếu có.
- Gain/loss on disposal.
- CIP/clearing/settlement.
- Các tài khoản điều chỉnh khác theo chart of accounts.

Account determination có thể phụ thuộc asset class, transaction type, depreciation area và ledger. Phải test từng loại giao dịch, không chỉ test một tài sản mua mới.

### 13.3. Mapping giá trị

Theo từng asset và area, cần mapping:
- Gross acquisition cost.
- Subsequent capitalization.
- Accumulated depreciation.
- Impairment/revaluation.
- Net book value.
- Current-year depreciation nếu hệ thống cần.
- Remaining useful life và kỳ tiếp theo.

Kiểm tra công thức giá trị nguồn và đích, rounding, currency, dấu Nợ/Có và ngày hiệu lực.

## 14. Quy trình nạp số dư tài sản mở

Một quy trình tham chiếu:

1. Chốt phạm vi, ngày và giờ nguồn.
2. Trích xuất asset master, value fields, depreciation terms và GL balances.
3. Làm sạch và phê duyệt mapping.
4. Nạp chart/account determination, asset class và organization master.
5. Nạp asset master theo thứ tự phụ thuộc.
6. Nạp số dư giá trị theo từng asset/depreciation area.
7. Nạp giao dịch năm hiện tại hoặc lịch sử theo chiến lược đã chọn.
8. Kiểm tra hệ thống tính khấu hao kỳ tiếp theo.
9. Đối chiếu asset subledger với GL.
10. Khóa batch, lưu báo cáo và ký xác nhận.

### 14.1. Thứ tự phụ thuộc

~~~mermaid
flowchart TD
    A["Chốt phạm vi và ngày cut-off"] --> B["Chuẩn hóa master và mapping"]
    B --> C["Nạp tổ chức, chart và asset class"]
    C --> D["Nạp asset master"]
    D --> E["Nạp nguyên giá và hao mòn theo area"]
    E --> F["Nạp lịch sử/khấu hao năm hiện tại nếu chọn"]
    F --> G["Chạy kiểm tra khấu hao kỳ kế tiếp"]
    G --> H["Đối chiếu asset subledger với GL"]
    H --> I{"Đạt ngưỡng và đủ chữ ký?"}
    I -->|Không| J["Exception, sửa và nạp lại có kiểm soát"]
    J --> H
    I -->|Có| K["Phê duyệt số dư mở và cutover"]
~~~

Không chạy khấu hao hoặc posting thật trên production chỉ để thử mapping. Dùng môi trường thử có thể đặt lại, batch riêng và dữ liệu được phê duyệt.

## 15. Nạp asset subledger và GL không ghi trùng

Đây là kiểm soát trọng yếu khi chuyển đổi.

### 15.1. Hai chiến lược thường gặp

**Chiến lược A — Nạp asset subledger và để ERP tạo bút toán GL:** hệ thống đích nhận master và giá trị tài sản; cơ chế tích hợp ghi tài khoản nguyên giá/hao mòn vào GL. Khi đó không nạp thêm journal tổng cho cùng các tài khoản và cùng phạm vi.

**Chiến lược B — Nạp asset subledger và GL opening balances riêng:** asset subledger được nạp theo chế độ không tạo lại bút toán hoặc qua clearing/control mechanism; GL được nạp số dư theo trial balance. Phải có bước reconcile để bảo đảm hai bên phản ánh cùng một số dư.

Không trộn hai chiến lược trên. Tùy ERP, có thể có quy trình migration chuyên biệt và clearing account; phải xác minh hành vi thực tế của công cụ, không giả định tên công cụ quyết định cách post.

### 15.2. Quy tắc không ghi thêm NBV

Giả sử:
- Nguyên giá tài sản: 120 triệu VND.
- Hao mòn lũy kế: 30 triệu VND.
- Giá trị còn lại: 90 triệu VND.

Nếu GL opening đã có Nợ tài khoản nguyên giá 120 và Có tài khoản hao mòn 30, không tạo thêm một bút toán Nợ tài sản 90. Giá trị 90 là số thuần để trình bày và đối chiếu, không phải một thành phần bổ sung.

### 15.3. Clearing account và kiểm soát

Nếu thiết kế dùng tài khoản clearing, phải xác định:
- Giao dịch nào ghi Nợ/Có clearing.
- Khi nào clearing phải về 0.
- Có chấp nhận số dư tạm thời trong cutover không?
- Ai điều tra chênh lệch và deadline đóng clearing?
- Cách chứng minh asset subledger, GL và clearing khớp.

Không dùng clearing account như nơi treo chênh lệch vô thời hạn.

## 16. Đối chiếu sổ tài sản và sổ cái

Đối chiếu phải thực hiện theo phạm vi nhỏ nhất có ý nghĩa, sau đó tổng hợp. Chỉ so tổng NBV có thể che giấu sai lệch nguyên giá và hao mòn bù trừ nhau.

### 16.1. Các lớp đối chiếu

| Lớp | Đối chiếu | Kết quả cần có |
|---|---|---|
| Asset identity | Legacy ID ↔ Target ID | Mỗi tài sản có mapping hoặc exception được duyệt. |
| Master | Class, entity, location, cost center, status | Không mất assignment bắt buộc. |
| Gross cost | Tổng nguyên giá theo asset/area ↔ GL cost account | Khớp theo phạm vi và currency. |
| Accumulated depreciation | Tổng hao mòn theo asset/area ↔ GL contra-asset | Khớp và đúng dấu. |
| NBV | Gross less accumulated/other adjustments | Tính lại và khớp báo cáo nguồn. |
| Depreciation expense | Khấu hao kỳ ↔ GL expense | Khớp sau posting và cut-off. |
| Transaction movement | Additions, transfers, retirements, impairment | Không mất hoặc nhân đôi movement. |

### 16.2. Công thức chênh lệch

Theo quy ước **đích trừ nguồn**:

\[
\Delta_{\text{gross}} = \text{Gross}_{\text{target}} - \text{Gross}_{\text{source}}
\]

\[
\Delta_{\text{accum}} = \text{AccumDep}_{\text{target}} - \text{AccumDep}_{\text{source}}
\]

\[
\Delta_{\text{NBV}} = \text{NBV}_{\text{target}} - \text{NBV}_{\text{source}}
\]

Cần công bố quy ước dấu trong báo cáo. Chênh lệch bằng 0 ở NBV không đủ nếu gross và accumulated depreciation lệch nhau nhưng triệt tiêu.

### 16.3. Phân tích chênh lệch

Phân loại:
- Sai mapping asset ID hoặc component.
- Sai account determination/asset class.
- Thiếu hoặc trùng nguyên giá.
- Hao mòn lũy kế sai kỳ hoặc sai dấu.
- Khác rounding/currency.
- Giao dịch sau cut-off hoặc chưa post.
- Khác depreciation area/book.
- Sai cách nạp subledger/GL hoặc clearing.
- Tài sản bị loại/đưa nhầm phạm vi.

Mỗi exception cần owner, nguyên nhân, giá trị, quyết định xử lý, bằng chứng và trạng thái đóng.

## 17. Ví dụ thực hành CT09: tài sản FA-01

### 17.1. Dữ kiện chốt

Công ty **CT09** sử dụng VND. Thời điểm chốt nguồn là **20:00 ngày 30/09/2026**, theo giờ Việt Nam. Đích là môi trường thử có thể đặt lại. Đơn vị của các số liệu trong bộ dữ kiện là **triệu đồng**.

Dòng tài sản cần chuyển:

| Khóa nguồn | Khóa đích | Loại | Giá trị còn lại | Dữ kiện chi tiết |
|---|---|---|---:|---|
| FA-01 | TS-01 | Tài sản cố định | 90 | Nguyên giá 120, hao mòn lũy kế 30 |

Bảng cân đối thử nguồn có:
- Bên Nợ: phải thu 130, tồn kho 60, **nguyên giá tài sản 120**, tiền 40.
- Bên Có: **hao mòn lũy kế 30**, phải trả 70, vốn 250.
- Tổng Nợ và tổng Có đều bằng **350 triệu VND**.

Dòng tài sản thể hiện giá trị còn lại 90 triệu VND; không ghi thêm 90 vào sổ cái. Dữ kiện không cung cấp ngày mua, ngày đưa vào sử dụng, phương pháp khấu hao, thời gian sử dụng còn lại, giá trị thu hồi hoặc depreciation area. Người học phải đánh dấu các trường này là cần bổ sung/xác minh trước khi có thể tính lịch khấu hao tương lai; không tự giả định.

### 17.2. Tự kiểm tra số học

\[
120 - 30 = 90\ \text{triệu VND}
\]

\[
130 + 60 + 120 + 40 = 350\ \text{triệu VND}
\]

\[
30 + 70 + 250 = 350\ \text{triệu VND}
\]

Hai bên cân bằng. Tuy nhiên, cân bằng trial balance không chứng minh mapping asset ID hoặc các trường khấu hao đúng. Cần kiểm tra riêng FA-01 → TS-01 và giá trị theo từng trường.

### 17.3. Cách nạp và kiểm soát

1. Giữ mapping FA-01 → TS-01 và external reference.
2. Nạp asset master với các trường nhận diện và tổ chức đã được xác minh.
3. Nạp nguyên giá 120 triệu và hao mòn lũy kế 30 triệu theo đúng area/book.
4. Xác định cơ chế GL: để subledger tạo bút toán hoặc nạp GL riêng theo chiến lược đã phê duyệt.
5. Không nạp thêm NBV 90 triệu như một số dư độc lập.
6. Đọc lại target asset và báo cáo GL; xác nhận gross 120, accumulated depreciation 30, NBV 90.
7. Kiểm tra tài khoản clearing bằng 0 hoặc giải thích số dư tạm theo kế hoạch được duyệt.

### 17.4. Giới hạn kết luận từ dữ liệu hiện có

Có thể xác nhận số học gross–accumulated depreciation–NBV và đối chiếu tổng tài khoản theo bộ dữ kiện. Chưa thể kết luận lịch khấu hao tương lai đúng nếu thiếu useful life, remaining life, method, residual value, in-service/depreciation start date và book/area. Đây là các trường cần lấy từ sổ tài sản hoặc được Asset Accounting Owner xác nhận.

## 18. Kiểm thử migration tài sản

Kiểm thử phải chứng minh dữ liệu chi tiết, số dư, khấu hao và GL hoạt động đúng sau nạp.

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| FA-01 | Nạp tài sản có gross 120, accumulated depreciation 30. | Target hiển thị NBV 90; không ghi thêm NBV vào GL. |
| FA-02 | Nạp trùng legacy asset ID trong cùng phạm vi. | Chặn hoặc đưa vào exception; không tạo tài sản thứ hai. |
| FA-03 | Thiếu asset class hoặc company code. | Không nạp thành công; báo trường bắt buộc. |
| FA-04 | Accumulated depreciation lớn hơn cơ sở giá trị trong trường hợp không có adjustment hợp lệ. | Validation cảnh báo/chặn để xác minh. |
| FA-05 | Tài sản đã khấu hao hết nhưng vẫn đang sử dụng. | Giữ master/status theo policy; NBV bằng 0. |
| FA-06 | Tài sản có nhiều depreciation area. | Giá trị và currency từng area được nạp đúng, không cộng trùng. |
| FA-07 | Có giao dịch tăng nguyên giá gần cut-off. | Giao dịch được phân loại đúng kỳ và không ghi hai lần. |
| FA-08 | Chạy khấu hao kỳ đầu sau migration. | Không tính lại khấu hao đã ghi nhận; số kỳ và giá trị theo policy. |
| FA-09 | Nạp asset subledger cùng GL opening balances. | Không sinh double posting; clearing/reconciliation đạt. |
| FA-10 | Mapping legacy FA-01 sang target TS-01. | Truy vết hai chiều được và không mất external ID. |
| FA-11 | Tài sản CIP chưa sẵn sàng sử dụng. | Không tự đưa vào tài sản đang khấu hao khi chưa đủ điều kiện. |
| FA-12 | Asset master hoặc payload thay đổi sau khi đã duyệt mapping. | Phải kiểm tra lại, lưu revision và phê duyệt thay đổi. |

### 18.1. Phân biệt SIT và UAT

- **SIT:** kiểm tra migration tool, schema, mapping, account determination, depreciation area, GL interface, duplicate handling và readback.
- **UAT:** kế toán tài sản kiểm tra danh mục, giá trị, vị trí, lịch khấu hao, báo cáo và quy trình tăng/giảm tài sản.
- **Finance reconciliation:** xác nhận gross, accumulated depreciation, NBV, expense và GL theo pháp nhân/ledger.
- **Operations/Asset Owner sign-off:** xác nhận danh tính, hiện trạng, vị trí, custodian và khả năng quản lý tài sản sau go-live.

## 19. Cutover và kiểm soát giao dịch quanh ngày chốt

### 19.1. Trước khi freeze

- Hoàn tất hoặc phân loại giao dịch mua, tăng nguyên giá, điều chuyển và thanh lý.
- Chạy khấu hao đến kỳ chốt theo policy.
- Đối chiếu sổ tài sản với GL.
- Chốt danh sách tài sản và trạng thái.
- Xác nhận không còn batch hoặc interface chưa xử lý mà ảnh hưởng số dư.
- Lưu snapshot nguồn, báo cáo và người phê duyệt.

### 19.2. Trong freeze và migration

- Dừng hoặc kiểm soát giao dịch làm thay đổi giá trị tài sản.
- Chỉ định người xử lý yêu cầu khẩn cấp và log ngoại lệ.
- Chạy batch theo thứ tự phụ thuộc.
- Đối chiếu số lượng tài sản, gross, accumulated depreciation, NBV và GL.
- Ghi rõ batch/run ID, thời điểm, người thực hiện và người kiểm tra.
- Không chạy đồng thời hai phương án nạp cho cùng đối tượng/sổ.

### 19.3. Sau khi mở hệ thống

- Mở giao dịch theo quyền và ngày hiệu lực đã duyệt.
- Xử lý các giao dịch phát sinh sau cut-off đúng một lần.
- Theo dõi interface, batch khấu hao và posting queue.
- Chạy báo cáo đối chiếu đầu kỳ và xác nhận không có chênh lệch mới.
- Lưu biên bản quyết định dự án riêng với nhật ký kỹ thuật và xác nhận nghiệp vụ.

## 20. Quản trị sai lệch và điều chỉnh sau migration

Khi target không khớp source, không sửa số dư ngay để làm cân tổng. Phải xác định chênh lệch nằm ở master, mapping, value, period, posting hay currency.

### 20.1. Quy trình xử lý

1. Mở exception với asset ID, area/book, account, giá trị và run ID.
2. Xác định chênh lệch gross, accumulated depreciation, NBV hay transaction.
3. Truy nguồn sang chứng từ, sổ chi tiết và GL.
4. Xác định lỗi do source, mapping, tool, timing hay rule đích.
5. Đề xuất sửa master, đảo/nạp lại hoặc bút toán điều chỉnh phù hợp.
6. Xin phê duyệt theo thẩm quyền Finance/Asset Accounting.
7. Thực hiện trong môi trường phù hợp, đọc lại và đối chiếu.
8. Đóng exception khi có bằng chứng và chữ ký.

### 20.2. Không che lấp sai lệch

Không dùng một journal tổng để ép GL bằng subledger nếu chưa xác định nguyên nhân. Không sửa accumulated depreciation mà không xem xét lịch khấu hao và các kỳ trước. Không đổi ngày bắt đầu khấu hao chỉ để giá trị cuối kỳ khớp. Mọi điều chỉnh phải giữ dấu vết nguồn và tác động đến kỳ kế toán.

## 21. Vai trò, bằng chứng và ký xác nhận

| Vai trò | Trách nhiệm |
|---|---|
| Asset Accounting Owner | Xác nhận master, class, giá trị và khấu hao. |
| Finance Controller | Xác nhận GL, kỳ, tài khoản và số dư mở. |
| Data Migration Lead | Mapping, batch, validation và log nạp. |
| Asset/Facility Owner | Xác nhận hiện trạng, vị trí, custodian và danh tính. |
| IT/ERP Integration | Connector, interface, migration tool và readback. |
| Internal Control/Audit | Kiểm tra phân quyền, bằng chứng và quy trình ngoại lệ. |
| Cutover Manager | Điều phối freeze, quyết định mở lại và biên bản. |

Bộ bằng chứng tối thiểu:
- Snapshot nguồn có ngày/giờ chốt.
- Danh sách legacy asset ID và target asset ID.
- Bảng mapping master, class, account và depreciation area.
- Báo cáo gross, accumulated depreciation, NBV theo asset và tổng hợp.
- Trial balance và báo cáo asset subledger.
- Log batch/run, rejected rows, retry và exception.
- Kết quả test khấu hao kỳ đầu.
- Biên bản đối chiếu, người lập, người kiểm tra và người phê duyệt.
- Quyết định go/no-go và danh sách giao dịch xử lý sau cut-off.

## 22. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách phòng ngừa |
|---|---|---|
| Ghi gross, accumulated depreciation và NBV như ba số dư độc lập | Ghi trùng tài sản hoặc sai GL. | Hiểu quan hệ gross − accumulated = NBV. |
| Nạp asset subledger tạo GL rồi lại nạp journal tổng | Double posting. | Chọn rõ một chiến lược subledger/GL và test. |
| Chỉ nạp NBV, bỏ nguyên giá và hao mòn | Mất dữ liệu lịch sử và cơ sở khấu hao. | Nạp các value fields cần thiết theo area. |
| Thiếu depreciation start date hoặc remaining life | Khấu hao kỳ sau sai. | Xác minh tham số trước khi nạp. |
| Dùng ngày hóa đơn thay ngày sẵn sàng sử dụng | Sai thời điểm bắt đầu khấu hao. | Mapping ngày và policy rõ ràng. |
| Gộp component có useful life khác nhau | Sai lịch khấu hao và kiểm soát. | Đánh giá componentization. |
| Trộn statutory và group book | Sai báo cáo và giá trị theo mục đích. | Tách depreciation area/book và ledger. |
| Không kiểm tài sản đã khấu hao hết | Mất danh mục tài sản còn sử dụng. | Giữ master/status theo policy. |
| Không đối chiếu từng asset | Tổng khớp nhưng mã tài sản bị hoán đổi. | Đối chiếu theo ID và các chiều chi tiết. |
| Điều chỉnh GL để cân mà không tìm root cause | Che lỗi migration, mất audit. | Exception, nguyên nhân và phê duyệt. |
| Không xử lý giao dịch gần cut-off | Giao dịch bị bỏ sót hoặc ghi hai lần. | Freeze, cut-off và quy tắc late transaction. |

## 23. Bài thực hành: chuyển tài sản FA-01 của CT09

### 23.1. Đề bài

Công ty **CT09** dùng VND. Thời điểm chốt nguồn là **20:00 ngày 30/09/2026**, giờ Việt Nam. Môi trường đích là môi trường thử có thể đặt lại. Đơn vị số liệu là triệu đồng.

Một tài sản có dữ liệu:
- Khóa nguồn: **FA-01**.
- Khóa đích đúng: **TS-01**.
- Giá trị còn lại trên dòng tài sản: **90 triệu VND**.
- Nguyên giá: **120 triệu VND**.
- Hao mòn lũy kế: **30 triệu VND**.

Trial balance tổng thể có Nợ 350 triệu VND và Có 350 triệu VND. Trong đó, bên Nợ có tài khoản nguyên giá tài sản 120 triệu; bên Có có tài khoản hao mòn lũy kế 30 triệu. Dòng tài sản thể hiện giá trị còn lại 90 triệu; **không ghi thêm 90 triệu vào sổ cái**. Các tài khoản còn lại trong trial balance được đối chiếu trong tổng thể dự án; bài này tập trung vào asset subledger và các tài khoản tài sản liên quan.

Bộ dữ kiện không cung cấp ngày mua, ngày vốn hóa, ngày sẵn sàng sử dụng, phương pháp khấu hao, useful life, remaining life, residual value hoặc depreciation area. Hãy liệt kê đây là dữ liệu cần bổ sung/xác minh, không tự đặt giá trị.

Yêu cầu:
1. Lập mapping FA-01 → TS-01 và xác định trường master bắt buộc.
2. Tính lại giá trị còn lại và giải thích vì sao không ghi thêm 90 triệu vào GL.
3. Đề xuất chiến lược nạp asset subledger và GL để tránh double posting.
4. Xây dựng bảng đối chiếu gross, accumulated depreciation và NBV.
5. Viết ít nhất sáu test case gồm duplicate, thiếu tham số khấu hao, nạp GL trùng, sai asset ID và readback.
6. Nêu bằng chứng và vai trò cần ký trước khi chấp nhận số dư mở.

### 23.2. Phần tự đối chiếu

- Mapping phải giữ được legacy ID FA-01 và target ID TS-01.
- Nguyên giá đích: 120 triệu VND.
- Hao mòn lũy kế đích: 30 triệu VND.
- Giá trị còn lại đích: 90 triệu VND.
- Chênh lệch gross, accumulated depreciation và NBV theo quy ước đích trừ nguồn đều bằng 0.
- Nếu asset subledger tự sinh bút toán GL, không nạp lại 120 Nợ và 30 Có bằng một journal khác.
- Nếu GL opening được nạp riêng, phải dùng cơ chế đã thiết kế để asset subledger không tạo bút toán trùng; đối chiếu tổng hai bên.
- Không tính lịch khấu hao tương lai khi chưa có tham số cần thiết; mở exception để bổ sung từ sổ nguồn/Asset Accounting Owner.
- Trial balance tổng thể vẫn có tổng Nợ 350 và tổng Có 350 triệu VND. Không cộng thêm 90 triệu vào một trong hai bên.

## 24. Checklist nghiệm thu dữ liệu tài sản cố định

- [ ] Đã chốt ngày/giờ, timezone, phạm vi pháp nhân và depreciation area/book.
- [ ] Có danh sách tài sản nguồn và mapping target duy nhất.
- [ ] Asset master có asset class, organization, location, custodian và trạng thái cần thiết.
- [ ] Acquisition, capitalization, in-service và depreciation start date được phân biệt.
- [ ] Nguyên giá và hao mòn lũy kế có nguồn, kỳ và currency rõ.
- [ ] NBV được tính/đối chiếu, không nạp như số dư bổ sung.
- [ ] Useful life, remaining life, method, residual value và depreciation convention được xác minh.
- [ ] Componentization và subnumber được xử lý đúng.
- [ ] Các depreciation area/book và ledger được mapping riêng.
- [ ] CIP, fully depreciated, impaired, revalued và pending disposal được phân loại.
- [ ] Chiến lược nạp asset subledger/GL được chọn rõ, không double posting.
- [ ] Đối chiếu gross, accumulated depreciation, NBV và depreciation expense đạt.
- [ ] Đã kiểm thử khấu hao kỳ đầu sau migration.
- [ ] Cut-off và giao dịch phát sinh sau chốt có quy trình xử lý.
- [ ] Duplicate, rejected rows, retry và exception có log.
- [ ] Asset Accounting, Finance, Asset Owner, IT và Cutover Manager ký xác nhận.
- [ ] Báo cáo, mapping, batch ID, log và quyết định go/no-go được lưu.
- [ ] Có kế hoạch theo dõi interface, depreciation run và GL reconciliation sau go-live.

**Kết luận:** khi chuyển tài sản cố định, cần giữ đúng danh tính và cấu trúc giá trị của từng tài sản. **Nguyên giá, hao mòn lũy kế và giá trị còn lại có quan hệ với nhau; giá trị còn lại không phải một số dư thứ ba để ghi thêm vào GL.** Chuyển đổi chỉ đạt khi asset subledger, depreciation area, tham số khấu hao và sổ cái khớp tại ngày chốt, không ghi trùng, có bằng chứng và được Asset Accounting cùng Finance phê duyệt.
