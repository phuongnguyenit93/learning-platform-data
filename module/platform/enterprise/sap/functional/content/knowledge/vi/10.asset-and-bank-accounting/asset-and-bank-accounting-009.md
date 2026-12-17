# Đối chiếu sổ tài sản hoặc giao dịch ngân hàng với sổ cái

## 1. Mục tiêu và cách hiểu kết quả đối chiếu

Đối chiếu cần chứng minh các con số có cùng phạm vi, có nguồn chứng từ rõ và giải thích được vận động. Một tổng bằng nhau chưa đủ nếu sai tài khoản, sai ledger, sai tài sản hoặc các dòng mở đang bù nhau. Một tổng khác nhau cũng chưa chứng minh phải ghi thêm bút toán nếu hai báo cáo đang lấy khác ngày, đồng tiền hoặc loại giá trị.

Bài học thuộc SAP_FUNCTIONAL, tập trung vào hai công việc:

- Đối chiếu FI-AA với G/L qua nguyên giá, khấu hao lũy kế, giá trị còn lại và biến động tài sản.
- Đối chiếu sao kê, G/L ngân hàng chính, tài khoản trung gian và các giao dịch thu/chi.

Hai ca thực hành độc lập, không cộng số liệu tài sản và ngân hàng thành một bảng tổng chung. Người học cần dựng được cầu nối, lần tới chứng từ, phân loại chênh lệch và xác định bước xử lý đúng nguồn.

Sau bài học, người học cần:

1. Chốt company code, ledger, depreciation area hoặc house bank account, đồng tiền và ngày/kỳ đối chiếu.
2. Phân biệt planned, posted, statement balance, số tiền đang chuyển và trạng thái clearing.
3. Kiểm tra riêng số dư đầu, biến động, số dư cuối thay vì chỉ so một con số cuối.
4. Đọc được bút toán tăng, giảm tài sản và bút toán ngân hàng qua clearing.
5. Phân biệt sai selection, khác thời điểm, khoản đang chuyển hợp lệ và lỗi xử lý thực sự.
6. Lập hồ sơ chênh lệch có bằng chứng, người xử lý và kết quả kiểm chứng.

Các ví dụ dùng triệu VND, một company code trong từng ca, không có thuế hoặc tỷ giá trừ khi nêu riêng. Mã tài khoản là ký hiệu học tập, không phải tài khoản SAP chuẩn. Tên ứng dụng và chức năng phải được đối chiếu trên sản phẩm/release thực tế.

## 2. Đối chiếu trong S/4HANA không có nghĩa tạo bút toán bù định kỳ

Trong S/4HANA, FI-AA tích hợp với Universal Journal. SAP nêu rằng G/L và Asset Accounting được đối chiếu liên tục theo mô hình này; các reconciliation posting định kỳ của kiến trúc cũ không còn là bước đóng kỳ cần thiết tương tự trước đây. Xem [Simplification List for SAP S/4HANA 2025](https://help.sap.com/doc/0df2ffddebab40cf9338488b2f18dc41/2025.latest/en-US/SIMPL_OP2025.pdf).

Điều đó không bỏ nhu cầu kiểm soát nghiệp vụ. Vẫn cần kiểm tra đúng phạm vi, tính đầy đủ của posting, trạng thái job, dữ liệu chuyển đổi, tài khoản báo cáo và các định giá song song. Hai báo cáo có thể khác nhau vì đang nhìn cùng dữ liệu theo selection hoặc cách tổng hợp khác.

Không áp dụng máy móc một chương trình đối chiếu hoặc cách sửa của classic FI-AA cho mọi hệ thống S/4HANA. Nếu phát hiện chênh lệch thực sau khi đã chuẩn hóa phạm vi, dùng công cụ chẩn đoán/chức năng được hỗ trợ cho phiên bản, giữ log và chuyển đúng bộ phận xử lý. Không sửa trực tiếp dữ liệu database hoặc post vào reconciliation account chỉ để làm tổng bằng nhau.

Đối với ngân hàng, Universal Journal cũng không thay thế sao kê bên ngoài. Một bút toán payment có thể đã được FI ghi nhưng ngân hàng chưa thực hiện. Ngược lại, phí hoặc lãi có thể đã xuất hiện ở ngân hàng nhưng chưa được post FI. Cần cầu nối giữa hai nguồn và các khoản đang chuyển.

### 2.1. Ba mức kết luận khác nhau

| Mức kiểm tra | Câu hỏi |
|---|---|
| Khớp số dư | Tổng theo cùng phạm vi có bằng nhau hoặc có cầu nối hợp lệ không? |
| Khớp giao dịch | Từng biến động có đúng nguồn, dấu, tài khoản, ngày và giá trị không? |
| Hoàn tất quy trình | Các khoản cần post/clearing đã hoàn tất; khoản còn chờ có cơ sở và người theo dõi không? |

Không dùng câu “đã đối chiếu” nếu chỉ mới khớp một tổng số dư mà chưa xác định các khoản mở bất thường. Với ngân hàng, một số khoản đang chuyển hợp lệ có thể còn tồn tại ở ngày chốt; tiêu chí là giải thích đầy đủ, không phải bắt mọi clearing balance bằng 0 bằng mọi cách.

### 2.2. Chênh lệch không giải thích được mới là phần cần giải quyết tiếp

Một cầu nối có thể bắt đầu từ hai số khác nhau và kết thúc ở cùng giá trị đã điều chỉnh. Những thành phần ở giữa phải là giao dịch cụ thể, có bằng chứng và không bị tính hai lần.

Không đưa một dòng “khác” bằng đúng phần chênh vào để lấy kết quả 0. Nếu chưa biết nguyên nhân, ghi đó là chênh lệch đang điều tra, không phải điều chỉnh đã được chứng minh.

## 3. Khóa phạm vi trước khi xuất và so báo cáo

### 3.1. Phạm vi cho tài sản

| Chiều | Phải thống nhất hoặc có cầu nối |
|---|---|
| Company code | Cùng đơn vị hạch toán |
| Asset/main number/subnumber | Cùng tập tài sản, bao gồm cả các asset đã giảm trong kỳ khi cần |
| Asset class | Không loại một class ở FI-AA nhưng giữ account của nó trong G/L |
| Depreciation area | Đúng valuation đang đối chiếu |
| Accounting principle/ledger | Đúng ánh xạ của valuation, không lấy theo tên đoán |
| Đồng tiền/currency type | Cùng vai trò tiền tệ và đơn vị hiển thị |
| Năm/kỳ/key date | Cùng phạm vi thời gian, kể cả kỳ điều chỉnh nếu áp dụng |
| Loại giá trị | Planned hay posted; ordinary, special, unplanned, revaluation… |
| Bộ G/L | Đủ account APC, accumulated depreciation và thành phần liên quan |
| Tình trạng chứng từ | Bao gồm đảo/điều chỉnh còn hiệu lực theo ngày chốt |
| Phân bổ tổ chức | Profit center/cost center/segment có cùng cách chọn không |

Một depreciation area không tự tương ứng với một ledger chỉ từ mã số. Trong ca học sẽ định nghĩa rõ area 01 thuộc ledger 0L; đó là lựa chọn của ca.

Nếu một báo cáo theo fiscal year của ledger và báo cáo khác theo khoảng ngày, phải kiểm tra chúng thực sự bao phủ cùng kỳ. Không mặc định năm lịch luôn trùng fiscal year trong mọi triển khai.

### 3.2. Phạm vi cho ngân hàng

| Chiều | Nội dung cần khóa |
|---|---|
| Tài khoản thực | Đúng số tài khoản/IBAN khi áp dụng, chủ tài khoản và currency |
| Company code/house bank/account ID | Dùng đủ định danh, không chỉ tên account |
| G/L approach | G/L riêng hay bank reconciliation account dùng chung |
| Bộ account | Main, incoming/outgoing clearing và tài khoản làm rõ liên quan |
| Statement | Đúng statement number, ngày đầu/cuối và loại số dư |
| Thời gian FI | Posting date, value date, key date và ngày clearing |
| Trạng thái | Imported, posted, chưa hoàn tất, reversed, open/cleared |
| Giao dịch đang chuyển | Khoản đã ghi FI nhưng chưa vào statement hoặc ngược lại |
| Dấu/đơn vị | Góc nhìn ngân hàng so với góc nhìn kế toán; VND hay triệu VND |
| Phạm vi tổng hợp | Một bank account hay tổng nhiều tài khoản trên shared G/L |

Bank statement balance không tự là available balance. Kế hoạch dòng tiền hoặc payment proposal cũng không thay cho số tiền ngân hàng đã thực hiện.

### 3.3. Lưu selection và thời điểm lấy dữ liệu

Một ảnh chụp số tổng thiếu filter thường không đủ để người khác lặp lại kết quả. Hồ sơ nên giữ ngày/giờ lấy dữ liệu, tên báo cáo, variant, key date, ledger, currency, tập account và các bộ lọc.

Nếu người khác post bổ sung trong lúc đang đối chiếu, hai lần xuất có thể khác nhau dù cùng kỳ. Ghi rõ thời điểm và lấy lại phần bị tác động thay vì suy rằng dữ liệu mất hoặc tự thêm số bù.

### 3.4. Kiểm tra quyền và độ đầy đủ dữ liệu

Một người chỉ được xem vài profit center hoặc account có thể nhận tổng khác người có quyền rộng hơn. Universal Journal dùng dữ liệu chung nhưng quyền truy cập có thể khác theo vai trò; SAP mô tả cơ chế này trong [Authorizations in Analytics for Universal Journal](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/76c59195039142338af63e8a1a7c016f.html).

Cần xác định giới hạn quyền hoặc selection, không đề nghị cấp toàn quyền như cách sửa mặc định. Người có quyền phù hợp có thể xác minh phần còn thiếu theo quy trình hỗ trợ.

## 4. Chọn báo cáo và bằng chứng phù hợp

### 4.1. Báo cáo tài sản

| Công cụ/nhóm báo cáo | Dùng để xem |
|---|---|
| Asset History Sheet | Số đầu, tăng, giảm, chuyển, khấu hao và số cuối theo cấu trúc biến động |
| Asset Balances | Giá trị tài sản theo phạm vi được chọn |
| Depreciation Lists | Khấu hao theo loại, kỳ và trạng thái báo cáo |
| Manage Fixed Assets/Asset Explorer theo phiên bản | Master, area, planned/posted values và giao dịch chi tiết |
| Journal/G/L balances và line items | Account, ledger, currency, document và tác động sổ cái |
| Log job tài sản | Tài sản/valuation đã xử lý, lỗi và trạng thái posting |

Trong mô hình báo cáo hiện hành, Asset History Sheet có key figure group cho posted values và planned values; các tham số còn gồm company code, ledger, area, fiscal year/period và currency role/branch. SAP mô tả trong [Asset History Sheet](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/91ebad8f1aef45cd9ce37bdf03479680.html).

Không lấy nhóm planned rồi so trực tiếp với G/L actual. Nếu chọn nhiều currency branch hoặc ledger, phải tách đúng trước khi tổng hợp.

Ứng dụng quản lý tài sản có thể hiển thị cả kế hoạch và đã post cùng trong một view. Cần đọc tên measure và kỳ; xem [Manage Fixed Assets](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/aec7ecb2ee11437bbbc2041572be9612.html).

### 4.2. Báo cáo ngân hàng

| Bằng chứng | Câu hỏi được trả lời |
|---|---|
| Sao kê từ ngân hàng | Ngân hàng đã ghi những giao dịch và số dư nào? |
| Statement/item trong SAP | Đã import, nhận diện và xử lý tới đâu? |
| G/L main line items/balance | Những tác động nào đã vào account chính? |
| Clearing open/cleared items | Những khoản nào còn chờ, đã match theo document/date nào? |
| Payment/receipt documents | Nguồn ghi FI và đối tác nào? |
| Trạng thái truyền/thực hiện | Lệnh đã gửi, được chấp nhận, bị trả hay chưa hoàn tất? |
| Master/connectivity/rules | Vì sao giao dịch được đưa vào tài khoản và G/L đó? |

Sao kê được import chưa đồng nghĩa mọi item đã post hoặc clearing. SAP phân biệt bước nhận file, tìm item, post/clear và xử lý những item chưa hoàn tất trong [Overview on Automatic Bank Statement Processing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/9929e3049c88402a8d56e437a3967e38.html).

### 4.3. Entry view, ledger view và key date

Khi cần so một ledger cụ thể, dùng view/bộ lọc thực sự cho biết ledger tương ứng. Entry view không tự thay cho ledger-specific analysis trong mọi trường hợp.

SAP mô tả lựa chọn open item theo key date, cleared item theo clearing date và sự khác nhau giữa entry view với general ledger view trong [Display Line Item Entry](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/ba77e6d5618047c9a306a33441267874.html).

Một dòng hiện tại đã cleared vào tháng sau vẫn có thể là open item tại ngày chốt tháng trước. Chỉ lọc “open hiện tại” có thể làm bảng đối chiếu lịch sử thiếu khoản.

## 5. Phương pháp đối chiếu từ tổng tới chi tiết

### 5.1. Bước 1 — Chốt phạm vi và lấy số dư đầu

Bắt đầu bằng số đầu đã được xác minh. Nếu số đầu sai, số cuối có thể lệch dù biến động kỳ hiện tại đúng. Kiểm tra cả số đầu APC/lũy kế của tài sản hoặc main/clearing của ngân hàng.

Không đưa số đầu vào như một dòng giao dịch mới trong kỳ rồi cộng lại. Với dữ liệu chuyển đổi, cần phân biệt giá trị kế thừa với phát sinh thực sau go-live.

### 5.2. Bước 2 — So tổng từng thành phần

Đối với tài sản, so riêng APC, accumulated depreciation và NBV. Đối với ngân hàng, so riêng main, từng clearing account và số dư statement.

Hai sai lệch có thể bù nhau ở tổng net. Ví dụ FI-AA có APC 620, lũy kế 210, NBV 410; G/L hiển thị APC 630, lũy kế 220, net cũng 410. NBV khớp nhưng hai thành phần vẫn lệch 10.

### 5.3. Bước 3 — Dựng cầu nối biến động

~~~text
Số đầu + Tăng - Giảm ± Điều chỉnh hợp lệ = Số cuối
~~~

Chia biến động thành nhóm nghiệp vụ không trùng nhau. Một khoản retirement có thể giảm cả APC và accumulated depreciation; không trừ cả APC và NBV retirement trong cùng một cầu nối NBV mà không hiểu quan hệ.

Với ngân hàng, khoản payment FI và dòng statement đối ứng clearing là hai bước của một chuỗi tiền, không phải hai lần công ty chi cùng số tiền.

### 5.4. Bước 4 — Khoanh vùng phần lệch

Phân tích theo account, asset class, asset/subnumber, kỳ, journal hoặc statement item. Bắt đầu ở mức có thể giải thích được, rồi drill-down đến dòng tạo chênh lệch.

Không chỉ tìm một dòng bằng đúng amount. Nhiều giao dịch có thể trùng số tiền; chênh lệch tổng có thể gồm nhiều khoản nhỏ hoặc dấu ngược.

### 5.5. Bước 5 — Ghép bằng khóa và quan hệ nguồn

Với FI, giữ company code, fiscal year, document number và line item phù hợp view; thêm ledger/currency khi cần tách Universal Journal. Với tài sản, giữ asset/subnumber, area và transaction type. Với ngân hàng, giữ account identity, statement/item và payment reference.

Khi xuất bảng và ghép dữ liệu, kiểm tra cardinality. Nếu một document được nối với nhiều dòng detail rồi amount header bị lặp, tổng trên bảng làm việc có thể sai dù SAP đúng.

Không “remove duplicates” chỉ theo amount hoặc document number bỏ qua company code/year. Trước loại dòng, xác định nó trùng thật hay là một dòng hợp lệ của ledger, currency hoặc item khác.

### 5.6. Bước 6 — Phân loại và xử lý đúng nguồn

| Loại | Ví dụ | Hướng xử lý |
|---|---|---|
| Khác selection | AA area GROUP so với G/L LOCAL | Sửa phạm vi so sánh |
| Khác loại giá trị | Planned so với posted | So đúng measure; kiểm tra posting cần thực hiện |
| Khác thời điểm | Payment chờ statement, fee đã có bank chưa có FI | Lập cầu nối và xử lý theo bằng chứng |
| Khoản còn chờ hợp lệ | Chi đang chuyển có reference và trạng thái | Theo dõi, không ghi bù vô căn cứ |
| Lỗi nghiệp vụ | Sai asset, sai bank account hoặc trùng receipt | Sửa chứng từ theo nguồn và trạng thái |
| Lỗi cấu hình | Sai mapping account/ledger/rule | Sửa thiết kế có kiểm chứng, xử lý document bị ảnh hưởng |
| Vấn đề dữ liệu/kỹ thuật | Chuyển đổi hoặc consistency lỗi thật | Giữ log, dùng công cụ chuẩn và hỗ trợ phù hợp |

### 5.7. Bước 7 — Đọc lại sau xử lý và chốt hồ sơ

Sau sửa selection, post hoặc clearing hợp lệ, lấy lại đúng phần dữ liệu bị tác động. Kiểm tra cả tổng, dòng và trạng thái, không chỉ số chênh đã về 0.

Kết luận cần ghi rõ: phạm vi đã khớp, khoản còn chờ hợp lệ, chênh chưa giải thích, owner và bước tiếp. Không đổi một chênh chưa rõ thành “timing” chỉ để đóng báo cáo.

## 6. Ca tài sản: dựng cầu nối APC, khấu hao và NBV

### 6.1. Dữ kiện đầy đủ

Đây là tình huống giả định độc lập. C710 đối chiếu nhóm máy móc AC_MACH tại cuối năm N:

| Phạm vi | Giá trị |
|---|---|
| Company code | C710 |
| Asset class/nhóm tài sản | AC_MACH |
| Depreciation area | 01 |
| Ledger | 0L theo thiết kế ca |
| Currency | VND, trình bày triệu VND |
| Ngày/kỳ chốt | 31/12/N, hết kỳ được chọn của năm N |
| Loại giá trị | Posted values |
| Thuế/tỷ giá/revaluation/transfer | Không xét |
| Các giá trị nêu là đã post | Có, trừ nhánh biến thể riêng |

Số đầu và biến động:

| Dữ kiện | Số tiền |
|---|---:|
| APC đầu năm | 600 |
| Khấu hao lũy kế đầu năm | 180 |
| NBV đầu năm | 420 |
| Acquisition tăng APC trong năm | 120 |
| APC tài sản bị loại bỏ trong năm | 100 |
| Khấu hao lũy kế gắn với phần bị loại bỏ | 40 |
| Ordinary depreciation của năm đã post | 60 |
| Unplanned depreciation của năm đã post | 10 |
| Tiền thu từ loại bỏ tài sản | 0 |

Khấu hao lũy kế trong bảng được trình bày bằng số dương thể hiện mức đã giảm tài sản. Phần 40 là toàn bộ lũy kế được loại theo chứng từ retirement tại thời điểm giảm, đã bao gồm các thành phần liên quan theo dữ kiện; không tính lại hoặc loại thêm lần nữa.

Ca không yêu cầu suy useful life từ tổng depreciation 60. Đây là tập tài sản với các giá trị đã xác định, không phải một asset mới được khấu hao theo một phép chia đơn giản.

### 6.2. Cầu nối APC

~~~text
APC cuối = 600 + 120 - 100 = 620
~~~

| Thành phần | Tác động APC |
|---|---:|
| Số đầu | +600 |
| Acquisition | +120 |
| Retirement | -100 |
| Số cuối | 620 |

Nếu báo cáo tài sản hiện closing APC 620, cần đối chiếu G/L APC cùng phạm vi cũng 620. Đồng thời kiểm tra turnover tăng 120 và giảm 100, không chỉ closing balance.

Một báo cáo chỉ lấy tài sản đang active hiện tại có thể bỏ phần lịch sử của asset đã giảm. Closing balance vẫn có thể đúng nhưng opening/movement presentation không đầy đủ cho mục đích asset history sheet.

### 6.3. Cầu nối khấu hao lũy kế

~~~text
Lũy kế cuối = 180 + 60 + 10 - 40 = 210
~~~

| Thành phần | Tác động tới mức khấu hao lũy kế dương |
|---|---:|
| Số đầu | +180 |
| Ordinary depreciation | +60 |
| Unplanned depreciation | +10 |
| Lũy kế loại khi retirement | -40 |
| Số cuối | 210 |

Chi phí khấu hao năm là 60 + 10 = 70 theo phân loại của ca; lũy kế cuối là 210. So 70 với 210 rồi kết luận chênh 140 là sai mục đích chỉ tiêu.

Nếu G/L có nhiều tài khoản lũy kế, phải cộng đúng bộ tài khoản. Không bỏ account unplanned chỉ vì tên báo cáo G/L đang gọi chung “accumulated depreciation”.

### 6.4. Cầu nối NBV theo hai cách

Cách 1 từ closing components:

~~~text
NBV cuối = APC cuối - Lũy kế cuối
         = 620 - 210
         = 410
~~~

Cách 2 từ opening NBV và biến động:

~~~text
NBV phần bị loại = 100 - 40 = 60

NBV cuối = 420 + 120 - 60 - 60 - 10
         = 410
~~~

Ở công thức thứ hai, 60 retirement NBV và 60 ordinary depreciation là hai khoản khác nhau dù bằng số tiền. Phải gắn nhãn rõ để không trừ nhầm.

Không lấy 420 + 120 - 100 - 60 - 10 rồi quên phần lũy kế 40 được loại. Cũng không trừ cả retirement APC 100 lẫn retirement NBV 60 trong cùng cầu nối NBV; đó là tính trùng tác động giảm.

### 6.5. Bút toán logic cần lần tới

Các dòng dưới đây giản lược nghiệp vụ; tài khoản cụ thể và chứng từ tích hợp phụ thuộc thiết kế.

| Nghiệp vụ | Nợ | Có | Số tiền |
|---|---|---|---:|
| Acquisition | APC | Đối ứng acquisition theo nguồn | 120 |
| Ordinary depreciation | DEP_EXP_ORD | ACC_ORD | 60 |
| Unplanned depreciation | DEP_EXP_UNP | ACC_UNP | 10 |
| Retirement không thu tiền | ACC_ORD | APC | 40 |
| Retirement không thu tiền | RET_LOSS | APC | 60 |

Hai dòng retirement thể hiện loại APC 100, loại lũy kế 40 và ghi nhận NBV loại bỏ 60 theo dữ kiện không thu tiền. Nếu có doanh thu thanh lý, thuế hoặc clearing account, bút toán thực sẽ có thêm thành phần; không áp dụng nguyên mẫu này.

RET_LOSS 60 không phải ordinary depreciation 60 và không được cộng vào báo cáo khấu hao năm chỉ vì cùng ở nhóm chi phí. Nếu một báo cáo P&L gom cả loss 60 và depreciation 70 thành 130, phải tách phân loại trước khi so với Depreciation Lists.

### 6.6. Đối chiếu theo từng account

Giả sử bộ G/L của ca có:

| Account | Số đầu theo vai trò | Tăng/giảm của năm | Số cuối |
|---|---:|---:|---:|
| APC_MACH | Nợ 600 | Nợ 120, Có 100 | Nợ 620 |
| ACC_ORD | Có 180 | Có 60, Nợ 40 | Có 200 |
| ACC_UNP | 0 | Có 10 | Có 10 |

Bảng so:

| Chỉ tiêu | FI-AA posted | G/L đã chọn đúng bộ account | Chênh |
|---|---:|---:|---:|
| APC | 620 | 620 | 0 |
| Lũy kế tổng, mức dương | 210 | 200 + 10 = 210 | 0 |
| NBV | 410 | 620 - 200 - 10 = 410 | 0 |

Nếu G/L selection chỉ lấy APC_MACH và ACC_ORD, người dùng sẽ thấy net 420 và tưởng AA thấp hơn G/L 10. Nguyên nhân trong dữ kiện là bỏ ACC_UNP, không phải cần post thêm khấu hao 10.

Mở rộng selection đúng sẽ giải quyết chênh báo cáo. Post thêm 10 khi nó đã có ở ACC_UNP sẽ ghi trùng.

### 6.7. Drill-down chứng từ khi một movement chưa khớp

Giả sử acquisition turnover trên G/L là 150 thay vì 120. Không kết luận ngay đã có acquisition thừa 30. Cần phân tích dòng Nợ/Có và phạm vi:

1. Có include thêm asset class hoặc account khác không.
2. Có reversal và repost khiến gross turnover khác net movement không.
3. Có bút toán chuyển loại tài sản hoặc chuyển account đang được gọi là acquisition không.
4. Có cùng ledger, currency và kỳ không.
5. Dòng 30 nào tạo khác biệt và nguồn nghiệp vụ là gì.

Một báo cáo gross debit 150 và credit reversal 30 vẫn có net addition 120. Nếu so gross debit với net acquisition sẽ tạo chênh giả 30.

### 6.8. Biến thể planned so với posted

Nhánh này thay đổi trạng thái của khoản unplanned 10: giả sử nó mới là planned amount, chưa được post tới G/L. Các dữ kiện khác giữ nguyên để phân tích; không cộng nhánh này vào ca đã hoàn tất.

Khi đó:

| Chỉ tiêu | Posted theo dữ kiện nhánh | Có tính thêm planned unplanned 10 |
|---|---:|---:|
| APC | 620 | 620 |
| Lũy kế dùng trong cách xem | 200 | 210 |
| NBV theo cách xem | 420 | 410 |

AA posted 420 và G/L net 420 có thể đang nhất quán. So AA planned 410 với G/L actual 420 tạo khác biệt 10 về trạng thái.

Việc tính lại khấu hao tạo planned values và việc depreciation posting đưa giá trị vào G/L là các bước khác nhau; SAP mô tả tại [Recalculate Depreciation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/d3357657a11a0522e10000000a44147b.html?locale=en-US&state=PRODUCTION&version=2608.500) và [Depreciation Posting Run](https://help.sap.com/docs/SAP_S4HANA_CLOUD/9e68f95f727744cf915ee5b38e792aa8/0d357657a11a0522e10000000a44147b.html?state=PRODUCTION&version=2602.500).

Nếu theo chính sách khoản 10 cần post trong kỳ, phải kiểm tra quy trình, kỳ và log rồi thực hiện đúng chức năng. Không sửa G/L bằng tay chỉ vì thấy planned thấp hơn actual.

### 6.9. Biến thể valuation khác

Giả sử GROUP có area 30 thuộc ledger 2L trong ca, cùng APC cuối 620 nhưng lũy kế cuối 225, NBV 395. Đây là dữ kiện valuation khác, không phải số thay thế của LOCAL.

LOCAL NBV 410 và GROUP NBV 395 chênh 15 có thể là khác biệt chính sách được giải thích. Cần so area 30 với ledger 2L, không so area 30 với 0L rồi yêu cầu “đồng bộ về 410”.

Cũng không cộng NBV 410 và 395 thành 805 tài sản của doanh nghiệp. Đó là hai cách định giá cùng tập tài sản.

### 6.10. Technical clearing khi acquisition tích hợp

Nếu acquisition dùng technical clearing, kiểm tra đúng phạm vi ledger group/accounting principle và account assignment liên quan. Không gộp nó vào nguyên giá cuối chỉ vì là tài khoản nhóm tài sản.

SAP mô tả technical clearing cho acquisition tích hợp được hệ thống kiểm soát và cân bằng theo ledger group trong [Examples: Integrated and Non-Integrated Acquisitions and Retirements for Unilateral Assets](https://help.sap.com/docs/SAP_ERP/b350210eef6443b6bb3a155840ff905c/9719a46e1b8441cd899fd8bff2c097a5.html).

Một số dư có vẻ chưa bằng 0 cần được drill-down đúng phạm vi và chuỗi document; không post tay vào tài khoản kỹ thuật để làm tổng đẹp. Tài khoản này khác bank clearing và khác giá trị tài sản thuần.

## 7. Ca ngân hàng: phân biệt main, khoản đang chuyển và điều chỉnh sổ

### 7.1. Dữ kiện và phạm vi

Đây là ca giả định độc lập với tài sản C710.

| Dữ liệu | Giá trị |
|---|---|
| Company code | C720 |
| Tài khoản thực | Tài khoản VND đã xác minh, số được che trong bài |
| House bank/account ID | HB72/VND01 |
| Main G/L | BANK_MAIN |
| Clearing chi/thu | BANK_OUT, BANK_IN |
| Approach | G/L main riêng theo balance sheet account approach |
| Ngày chốt | 31/10/N |
| Số dư đầu main và statement | Nợ/tiền có 2.000 |
| Số dư đầu clearing | 0 |
| Thuế/tỷ giá | Không xét |

Các giao dịch:

| Mã | Dữ kiện tới ngày chốt |
|---|---|
| P1 | Chi 300 đã ghi FI, ngân hàng thực hiện và statement đã post/clearing đầy đủ |
| R1 | Thu 180 đã ghi FI, ngân hàng xác nhận và statement đã post/clearing đầy đủ |
| P2 | Chi 90 đã ghi qua BANK_OUT; chưa vào statement tới 31/10; ngân hàng thực hiện 05/11/N |
| R2 | Khoản thu/chuyển vào 40 đã ghi qua BANK_IN theo bằng chứng của quy trình; chưa vào statement tới 31/10; ngân hàng ghi Có 02/11/N |
| F1 | Phí 5 đã xuất hiện trên statement 31/10; FI chưa post tại lúc bắt đầu đối chiếu |
| I1 | Lãi tiền gửi 2 đã xuất hiện trên statement 31/10; FI chưa post tại lúc bắt đầu đối chiếu |

Không có khoản khác, không có bank error trong ca chính. P2/R2 là khoản đang chuyển đã được xác minh, không phải giả định lấy từ việc chưa match.

Ghi nhận R2 theo clearing là dữ kiện của luồng được chọn. Không suy mọi bằng chứng khách gửi tiền đều đủ để gọi là tiền khả dụng tại ngân hàng.

### 7.2. Bút toán của P1 và R1 đã hoàn tất

Chi P1:

| Bước | Nợ | Có | Số tiền |
|---|---|---|---:|
| FI payment | Nhà cung cấp | BANK_OUT | 300 |
| Statement | BANK_OUT | BANK_MAIN | 300 |

Thu R1:

| Bước | Nợ | Có | Số tiền |
|---|---|---|---:|
| FI receipt | BANK_IN | Khách hàng | 180 |
| Statement | BANK_MAIN | BANK_IN | 180 |

Các cặp clearing của P1/R1 đã có document/date đúng. Sau hai giao dịch, main là:

~~~text
2.000 - 300 + 180 = 1.880
~~~

Không cộng thêm 300 chi và 180 thu từ cả payment/receipt lẫn statement thành hai lần tăng giảm main.

### 7.3. P2 và R2 còn ở tài khoản trung gian

P2: Nợ nhà cung cấp 90/Có BANK_OUT 90.

R2 theo dữ kiện ca: Nợ BANK_IN 40/Có khách hàng 40.

Tại 31/10, chưa có dòng statement đối ứng chúng. Trước post phí/lãi:

| Account | Số dư có dấu, Nợ dương/Có âm |
|---|---:|
| BANK_MAIN | +1.880 |
| BANK_OUT | -90 |
| BANK_IN | +40 |
| Tổng bộ account có dấu | +1.830 |

Tổng 1.830 phản ánh phạm vi kế toán có các khoản đang chuyển của ca; không đồng nghĩa statement đã có số 1.830.

### 7.4. Số dư statement

Ngân hàng đã có P1, R1, F1 và I1:

~~~text
Statement cuối = 2.000 - 300 + 180 - 5 + 2
               = 1.877
~~~

P2 90 và R2 40 chưa nằm trên statement ngày chốt. Không sửa statement thành có hai khoản đó chỉ để khớp tổng nội bộ.

### 7.5. Hai lớp đối chiếu, không trộn công thức

**Lớp A: main với statement.**

Main đang 1.880; statement 1.877. Phí 5 và lãi 2 chưa post FI giải thích chênh lệch net 3.

~~~text
Main sau xử lý phí/lãi = 1.880 - 5 + 2 = 1.877
~~~

P2 và R2 đang ở clearing, chưa tác động main trong mô hình này; không trừ thêm 90/cộng 40 vào main khi mục tiêu là đối chiếu main với statement.

**Lớp B: bộ giá trị kế toán có khoản đang chuyển.**

Tổng BANK_MAIN + BANK_IN + BANK_OUT trước phí/lãi là 1.830. Sau phí/lãi, tổng là 1.827.

Điều chỉnh statement theo các khoản đang chuyển đã chứng minh:

~~~text
Statement điều chỉnh = 1.877 + 40 - 90 = 1.827
Sổ điều chỉnh         = 1.830 - 5 + 2 = 1.827
~~~

Hai lớp cùng đúng với dữ kiện nhưng trả lời hai câu hỏi khác nhau. Không bắt main bằng 1.827 rồi post bù 50; như vậy sẽ làm sai main đang được đối chiếu với statement.

### 7.6. Ghi phí và lãi đúng nguồn

Sau xác minh các dòng F1/I1 và quyết định xử lý, bút toán giản lược:

| Nợ | Có | Số tiền |
|---|---|---:|
| Chi phí ngân hàng | BANK_MAIN | 5 |
| BANK_MAIN | Thu nhập lãi | 2 |

Ca giả định được phép post với ngày hạch toán thuộc 31/10/N và kỳ còn mở theo quy trình. Nếu thực tế post sang ngày/kỳ khác, cần trình bày cầu nối tại ngày chốt theo hiệu lực thực; không tự coi bút toán tháng sau đã sửa số tháng trước.

Sau xử lý thuộc kỳ:

| Account | Số dư |
|---|---:|
| BANK_MAIN | Nợ 1.877 |
| BANK_OUT | Có 90 |
| BANK_IN | Nợ 40 |
| Tổng bộ account có dấu | Nợ 1.827 |

Main khớp statement; clearing còn 90/40 hợp lệ. Không ép hai khoản này về 0 tại 31/10 khi ngân hàng thực hiện sau ngày chốt.

### 7.7. Kiểm tra tiếp sau ngày chốt

Ngày 02/11, khi R2 xuất hiện và được post đúng: Nợ BANK_MAIN 40/Có BANK_IN 40; ghép với dòng thu gốc để clearing.

Ngày 05/11, khi P2 xuất hiện và được post đúng: Nợ BANK_OUT 90/Có BANK_MAIN 90; ghép với payment gốc.

Nếu tới ngày xem hiện tại các item đã cleared, báo cáo open tại 31/10 vẫn phải thể hiện trạng thái của chúng ở ngày đó. Không lấy danh sách chỉ còn mở hiện tại làm bằng chứng rằng ngày 31/10 không có tiền đang chuyển.

Khi reprocess statement, kiểm tra các document đã được tạo ở bước trước để không post main hoặc subledger thêm lần nữa. Ứng dụng Reprocess Bank Statement Items phục vụ xử lý các item chưa hoàn tất và hiển thị kết quả journal theo quy trình; xem [Reprocess Bank Statement Items](https://help.sap.com/docs/s4hana-cloud-best-practices/accounts-receivable-j59-no/reprocess-bank-statement-items?locale=en-US&state=PRODUCTION&version=2608).

### 7.8. Phân biệt pending hợp lệ và khoản treo bất thường

P2/R2 được chấp nhận là đang chuyển vì có chứng từ gốc, đúng tài khoản, reference, trạng thái và bằng chứng xử lý sau ngày chốt. Chỉ một item cũ chưa clearing không đủ để gọi là timing difference hợp lệ.

Với khoản chưa có chứng cứ, ghi rõ đang điều tra và owner. Kiểm tra lệnh bị trả, giao dịch hủy, thiếu statement, sai tài khoản, sai amount hoặc post trùng. Không dùng cùng nhãn “đang chuyển” cho mọi số dư lâu ngày.

### 7.9. Shared bank reconciliation account

Nếu nhiều tài khoản thực dùng chung bank reconciliation account, phải đối chiếu từng bank account trước rồi mới cộng các phạm vi không trùng. SAP cho phép bộ G/L được chia sẻ theo mô hình này; xem [Assigning G/L Accounts to House Bank Accounts](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/3247e8093a34431ab7423653835a1d8f.html?locale=en-US).

Một khoản thu vào bank B nhưng mang account ID bank A có thể giữ tổng G/L đúng. Điều đó không làm đối chiếu từng statement đúng. Cần đầy đủ house bank/account identity và scope báo cáo.

Không cộng số dư từng bank account với tổng shared G/L như hai nguồn tiền khác nhau.

## 8. Những kiểu chênh lệch dễ bị kết luận sai

### 8.1. NBV khớp nhưng APC và lũy kế cùng lệch

| Chỉ tiêu | FI-AA | G/L được đem so |
|---|---:|---:|
| APC | 620 | 630 |
| Lũy kế, mức dương | 210 | 220 |
| NBV | 410 | 410 |

Chênh net bằng 0 không giải thích hai lệch gross 10. Có thể selection account/asset không tương thích, hoặc dữ liệu/bút toán cần điều tra. Cần lần tới các dòng tạo 10 ở APC và lũy kế; không bỏ qua vì NBV bằng nhau.

Ngược lại, cũng không post hai bút toán 10 trước khi biết lý do. Nếu G/L đang bao gồm thêm một asset ngoài phạm vi AA, sửa selection là việc cần làm.

### 8.2. Khấu hao chi phí khác khấu hao lũy kế

P&L kỳ hiện tại cho expense; accumulated depreciation trên balance sheet giữ nhiều kỳ và bị giảm khi retirement. Hai số không có cùng công thức.

Trong ca tài sản, 70 chi phí khấu hao năm không bằng 210 lũy kế cuối. Retirement làm giảm accumulated 40 nhưng không tự là khoản giảm ordinary depreciation expense năm 40.

Cần dùng movement bridge và đúng account set. Nếu tài khoản chi phí gộp nhiều loại điều chỉnh, tách component trước so báo cáo tài sản.

### 8.3. Statement đã post nhưng khoản phải thu chưa clearing

Một statement item có thể được post on-account hoặc vào account làm rõ khi chưa nhận diện đủ invoice. Khi đó main có thể đúng nhưng customer invoice vẫn mở.

SAP mô tả các action của processing rule và khả năng on-account posting có trạng thái riêng trong [How to Create Processing Rules](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/4865ed7d26304aa1b011db7a52131bea.html).

Vì vậy cần kiểm tra cả bank posting và AP/AR allocation. Không tạo lại khoản thu chỉ vì invoice chưa đóng trong khi tiền đã được ghi main một lần.

### 8.4. Clearing balance bằng 0 nhưng ghép sai phạm vi

Giả sử shared clearing có Nợ 50 thuộc bank A và Có 50 thuộc bank B. Tổng account có thể 0, nhưng không chứng minh hai dòng được phép clearing với nhau.

Giữ company code, house bank/account, currency và reference. Nếu giao dịch thật là chuyển tiền giữa A/B, cần chuỗi transfer có căn cứ; nếu hai dòng không cùng nghiệp vụ, không ghép chỉ để giảm danh sách open item.

Khái niệm account clearing là ghép các item phù hợp, khác với tạo thêm một giao dịch tiền. SAP trình bày cơ chế posting with clearing, account clearing và reset/reverse trong [Clearing Process](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/a21af993466648b994144cdd15ab1a39.html).

### 8.5. Một tiền nhận được ghi hai lần ở main

Nếu đã ghi Nợ main/Có customer từ thao tác thủ công, rồi statement lại ghi Nợ main/Có clearing cho cùng tiền, main có thể tăng hai lần còn clearing mang số Có treo. Tổng main cộng clearing đôi khi vẫn đúng vì chúng bù nhau.

Không chỉ so tổng bộ account rồi kết luận hoàn tất. Cần kiểm tra main, clearing, subledger và luồng được chọn riêng. Không tạo “receipt bổ sung” để xóa clearing khi tiền đã được ghi rồi.

### 8.6. Sai dấu hoặc sai đơn vị

Sao kê có thể diễn giải debit/credit theo góc nhìn ngân hàng. Khi tiền công ty giảm, main của công ty thường có chiều Có trong mô hình ca, dù file dùng nhãn debit.

Một báo cáo hiển thị VND và bảng làm việc hiển thị triệu VND có thể lệch đúng hệ số 1.000.000. Kiểm tra đơn vị và dấu trước khi điều tra account determination.

Với nhiều currency type, không cộng các amount của cùng dòng ở VND và USD thành tổng tiền. Nếu dùng display currency, ghi rõ phép quy đổi và nguồn; không coi nó tự giống giá trị lịch sử của một currency branch khác.

### 8.7. Khác ngày chốt hoặc thời điểm ghi sổ

Một statement ngày 31/10 được post FI ngày 01/11 chưa tự nằm trong G/L key date 31/10. Một journal được nhập sau nhưng có posting date 31/10 có thể thuộc số tháng 10 nếu hợp lệ theo quy trình.

Vì vậy cần ngày chứng từ, posting date, value date, statement date và clearing date đúng mục đích. Không sửa ngày chỉ để đối chiếu khớp mà chưa có cơ sở và quyền xử lý kỳ.

### 8.8. Giao dịch ngân hàng bị trả lại

Payment có thể đã clearing nhà cung cấp/khách hàng nhưng về sau ngân hàng trả giao dịch. Quy trình trả lại có thể cần mở lại item, xử lý payment document và post statement return theo chức năng được hỗ trợ.

SAP mô tả quan hệ giữa statement item trả lại, reset/reversal và các chứng từ liên quan trong [Overview on Processing Returned Payments](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/e4a674b11d0c4dc18fe6cca3a84d7acf.html).

Không chỉ clearing khoản return với một fee hoặc ghi doanh thu/chi phí cho toàn bộ tiền gốc. Cần theo original payment, return reference, phí trả lại nếu có và nghĩa vụ còn phải thanh toán.

### 8.9. Chuyển đổi hoặc đổi cấu hình giữa kỳ

Thay mapping master sau khi post không tự chứng minh chứng từ lịch sử đã được sửa. Khi chuyển sang ledger, area hoặc account mới, cần theo phạm vi cũ/mới và dữ liệu chuyển.

Một số chênh cần công cụ kiểm tra nhất quán theo release hoặc xử lý hỗ trợ. Báo rõ điều kiện tái hiện, selection, amount, document và log. Không tự chạy chương trình sửa dữ liệu của phiên bản khác hoặc chỉnh database.

## 9. Cách xử lý chênh lệch có thể kiểm chứng

### 9.1. Sổ theo dõi chênh lệch

| Trường | Nội dung |
|---|---|
| Mã đối chiếu | Nhận diện kỳ và phạm vi |
| Nguồn A/B | Báo cáo, statement hoặc journal được so |
| Scope | Company code, ledger/area hoặc bank account, currency, key date |
| Amount và dấu | Giá trị từng phía, chênh lệch có cùng đơn vị |
| Khóa chứng từ | Asset/document hoặc statement/payment reference |
| Phân loại | Selection, timing, pending hợp lệ, posting, configuration, technical |
| Bằng chứng | File nguồn, màn hình filter, document và log cần thiết |
| Owner và bước tiếp | Ai giải quyết việc gì, ngày dự kiến |
| Cách xử lý | Sửa selection, post, clearing, đảo/điều chỉnh hoặc chờ bằng chứng |
| Kết quả | Số sau xử lý, chứng từ mới, khoản còn mở và lý do |

“Chênh 10 đã xử lý” chưa đủ. Cần ghi 10 do bỏ account ACC_UNP hay 10 mới được post vì planned chưa posted; hai cách có hậu quả khác nhau.

### 9.2. Những điều chỉnh không tạo journal mới

Các việc sau có thể giải quyết chênh báo cáo mà không có nghiệp vụ tiền/tài sản mới:

- Chọn đúng ledger, area, currency, account set và kỳ.
- Đổi từ planned sang posted để so actual.
- Sửa cách tổng hợp hoặc phép nối làm lặp dòng trong bảng làm việc.
- Đọc open item tại key date thay vì hiện tại.
- Tách gross turnover khỏi net movement.
- Tách từng bank account trong shared G/L.

Sau sửa, lưu selection và kết quả để người khác lặp lại. Không cần tạo bút toán chỉ để có một số document “chứng minh đã xử lý”.

### 9.3. Những điều chỉnh có chứng từ kế toán

Khi xác định thiếu nghiệp vụ thật như fee/lãi đã có bằng chứng, depreciation cần post theo chính sách hoặc giao dịch bị ghi sai nguồn, dùng chức năng phù hợp và kỳ hạch toán hợp lệ.

Trước thao tác, xác định document đã có, trạng thái clearing, hệ thống nguồn và tác động tới subledger/ledger khác. Chọn bút toán đúng bản chất, không chỉ account đang có chênh.

Nếu invoice/billing/asset transaction sinh từ một ứng dụng nguồn, xử lý theo quy trình nguồn khi cần để giữ trạng thái nhất quán. Không đảo một phần tại FI rồi mặc định mọi luồng khác tự đồng bộ.

### 9.4. Những khoản chưa cần ghi bù tại ngày chốt

P2/R2 trong ca ngân hàng là ví dụ: còn clearing nhưng có bằng chứng đang chuyển và được giải quyết ở kỳ sau. Cần giữ lịch và follow-up, không xóa item ngày 31/10.

Nếu ngân hàng xác nhận lỗi, cần hồ sơ và phương án kế toán theo chính sách thực tế. Không tự ghi expense cho một debit ngân hàng đang bị khiếu nại chỉ vì nó làm statement khớp. Có thể cần cách phản ánh khác hoặc một reconciling item có cơ sở; người chịu trách nhiệm phải xác định.

Khoản chưa rõ không được coi như một timing item đã được chấp nhận. Giữ trạng thái đang điều tra và không che nó bằng một điều chỉnh vô căn cứ.

### 9.5. Xác minh sau xử lý

Đọc lại cùng scope ban đầu và thêm scope liên quan bị tác động:

| Đã xử lý gì | Cần đọc lại |
|---|---|
| Sửa selection account | APC, lũy kế, NBV và filter đầy đủ |
| Post depreciation | Log, asset posted values, journal đúng ledger/kỳ |
| Post fee/lãi | Main, statement item, expense/income và tránh trùng |
| Clearing | Từng item, clearing document/date, số còn lại |
| Reset/đảo | Document gốc/đảo, item mở lại, nguồn tích hợp |
| Sửa mapping | Giao dịch thử phù hợp, lịch sử affected documents và phạm vi tương lai |
| Sửa bảng làm việc | Tổng dòng gốc, số dòng, khóa và phép nối |

Không chỉ đọc con số final difference. Hai sai mới có thể bù nhau và làm tổng 0.

## 10. Bằng chứng và tiêu chí chốt

### 10.1. Với tài sản

Một kết quả đủ rõ cần có:

- Scope cố định: company code, area, ledger, currency và kỳ.
- Số đầu, tăng/giảm/chuyển/khấu hao, số cuối theo posted values.
- G/L account set và dấu được thống nhất.
- Journal/asset transaction giải thích các movement quan trọng.
- Planned amounts hoặc job chưa post được tách khỏi actual.
- Các chênh valuation có căn cứ, không cộng trùng area.

Không tuyên bố whole company đã khớp nếu mới kiểm tra một asset class hoặc một ledger.

### 10.2. Với ngân hàng

Cần có statement được xác minh, main cùng scope, clearing open item tại ngày chốt và các khoản còn chờ được giải thích theo từng reference. Nếu nhiều tài khoản dùng chung G/L, có kết quả riêng từng tài khoản thực.

Main khớp statement không đủ nếu AR/AP allocation sai. Clearing balance 0 không đủ nếu item còn mở hoặc bị ghép sai giao dịch. Payment status và bank execution cần được phân biệt.

### 10.3. Bốn trạng thái kết luận hữu ích

| Kết luận | Ý nghĩa |
|---|---|
| Khớp trong phạm vi đã chốt | Tổng và thành phần/giao dịch được kiểm chứng, không có chênh chưa giải thích |
| Khớp sau cầu nối hợp lệ | Có khoản timing/pending được chứng minh, giá trị điều chỉnh nhất quán |
| Đang xử lý chênh đã xác định | Nguyên nhân rõ, còn bước post/clearing/sửa được theo dõi |
| Chưa đủ bằng chứng | Còn khoản chưa rõ hoặc thiếu dữ liệu, chưa kết luận khớp |

Không dùng “PASS” cho toàn bộ kỳ chỉ vì phần lệch nhỏ. Ngưỡng xử lý theo chính sách có thể khác, nhưng nguyên nhân và cách giải quyết vẫn phải được ghi rõ.

## 11. Tình huống chẩn đoán nhanh

| Dấu hiệu | Khả năng cần kiểm tra trước |
|---|---|
| Lệch đúng một kỳ depreciation | Kỳ selection, run chưa post hoặc start date |
| Lệch bằng unplanned amount | Chọn thiếu account hoặc planned/posted khác nhau |
| NBV khớp nhưng gross lệch | Scope APC/lũy kế hoặc hai lỗi bù nhau |
| Acquisition gross lớn hơn AA net | Reversal/repost, transfer hoặc classification |
| Lệch ở một ledger | Mapping valuation, ledger view, ledger-specific document |
| AA/G/L hiện tại đúng nhưng file cũ lệch | Khác thời điểm lấy dữ liệu hoặc posting bổ sung |
| Main khác statement bằng fee net | Item fee/lãi chưa post, nhưng cần chứng từ xác nhận |
| Main khớp nhưng clearing dư | Tiền đang chuyển, thiếu match, return hoặc trùng luồng |
| Shared G/L khớp tổng, một bank lệch | Sai house bank/account identity |
| Tổng thay đổi sau khi ghép Excel | Join một-nhiều, lặp header hoặc mất currency/ledger |
| Open hiện tại 0 nhưng key date có số | Clearing sau ngày chốt, cần xem lịch sử |
| Bù bằng journal xong nhưng kỳ sau lệch lại | Sửa tổng mà chưa sửa nguồn/mapping/terms |

Bảng này định hướng điều tra, không thay bằng chứng. Không chọn nguyên nhân chỉ vì số tiền “có vẻ giống”.

## 12. Bài tập thực hành

Mỗi bài độc lập. Đơn vị triệu VND, không thuế/tỷ giá trừ khi nêu. Giữ riêng các ca tài sản và ngân hàng.

### Bài 1 — Phạm vi và kết luận

Đánh giá đúng/sai:

1. Universal Journal làm không cần kiểm tra scope báo cáo FI-AA/G/L nữa.
2. Planned NBV thấp hơn G/L actual luôn nghĩa là thiếu bút toán.
3. NBV khớp là đủ dù APC và accumulated depreciation không khớp.
4. Main khớp statement nhưng còn payment đang chuyển có thể là kết quả hợp lệ.
5. Clearing balance 0 luôn chứng minh mọi item đã clearing.
6. Item được clearing tháng sau có thể vẫn là open tại ngày chốt tháng trước.
7. Hai valuation của cùng tài sản được cộng để ra tổng giá trị đầu tư.
8. Sửa filter hoặc sửa phép nối bảng có thể giải quyết chênh mà không cần journal mới.

### Bài 2 — Cầu nối tài sản

C810/area 01/ledger 0L có dữ kiện posted cho cùng kỳ:

| Dữ kiện | Giá trị |
|---|---:|
| APC đầu | 900 |
| Lũy kế đầu | 300 |
| Acquisition | 150 |
| Retirement APC | 200 |
| Lũy kế loại theo retirement | 80 |
| Ordinary depreciation năm | 90 |
| Unplanned depreciation năm | 15 |

Không có movement khác. Tài sản retirement không thu tiền. Lũy kế đầu và retirement trong bài thuộc ordinary account; unplanned account đầu 0.

Yêu cầu tính APC, accumulated depreciation và NBV cuối theo hai cách. Tính ordinary accumulated account cuối và tổng accumulated. Nếu G/L selection bỏ unplanned account, NBV được báo sẽ là bao nhiêu và lệch thế nào?

### Bài 3 — Net khớp nhưng gross chưa khớp

FI-AA posted có APC 700, accumulated 250, NBV 450. Bảng G/L được đem so có APC 715, accumulated 265, net 450.

Có được kết luận hoàn tất không? Tính từng chênh gross và nêu ít nhất ba nhóm bằng chứng cần kiểm tra. Có đủ cơ sở post ngay hai điều chỉnh 15 không?

### Bài 4 — Planned cả năm và actual chín tháng

Một asset có APC 300, lũy kế đầu năm 60. Khấu hao ordinary kế hoạch cả năm là 60, đều 5 mỗi tháng. Tới 30/09, đã post đủ 9 tháng là 45; không có movement khác.

Yêu cầu tính G/L accumulated và NBV tại 30/09, NBV dự kiến cuối năm nếu post đủ kế hoạch. Một người so kế hoạch cuối năm với actual 30/09 và muốn post ngay 15 bổ sung: đánh giá đề xuất đó.

### Bài 5 — Đối chiếu ngân hàng hai lớp

C820 có main đầu kỳ 1.500; clearing đầu 0. Chi 250 và thu 120 đã hoàn tất cả FI/statement. Chi chờ ngân hàng 70 đã ghi Có OUT; khoản thu đang chuyển 30 đã ghi Nợ IN. Statement có phí 4 và lãi 1 mà FI chưa ghi lúc đối chiếu.

Không có giao dịch khác. Các khoản 70/30 được xác minh chưa vào statement tại key date. Kỳ còn mở và được phép ghi fee/lãi vào đúng kỳ của bài.

Yêu cầu:

- Tính main, OUT, IN và tổng có dấu trước fee/lãi.
- Tính statement cuối.
- Dựng cầu nối main↔statement.
- Dựng cầu nối statement điều chỉnh↔tổng sổ điều chỉnh.
- Nêu số dư từng account sau post fee/lãi; có cần xóa OUT/IN về 0 ngay không?

### Bài 6 — Clearing sau ngày chốt

Một payment 20 được ghi FI vào 25/09/N và nằm trên clearing chi. Ngân hàng thực hiện, statement post và item được clearing vào 03/10/N. Bạn đối chiếu tại 30/09/N nhưng lấy báo cáo chỉ có open item hiện tại sau 03/10, kết quả không có dòng 20.

Báo cáo này có đủ cho ngày chốt không? Dòng 20 cần được nhìn thế nào tại 30/09? Nêu các ngày và document cần kiểm tra.

### Bài 7 — Cùng amount, khác bank account

Shared clearing G/L có Nợ 50 liên quan bank A và Có 50 liên quan bank B. Chưa có dữ kiện chứng minh đây là hai bước của một chuyển tiền nội bộ; reference và statement thuộc hai giao dịch khác nhau.

Tổng G/L bằng bao nhiêu? Có được clearing chỉ vì cân amount không? Cần thêm dữ liệu gì để giải quyết?

### Bài 8 — Tổng bị lặp sau khi xuất dữ liệu

Một acquisition document có header total 120, gồm ba asset line 50, 40 và 30. Bảng làm việc nối header vào từng asset line rồi cộng cột header amount, ra 360. G/L đúng của acquisition là 120.

Tính phần chênh do cách tổng hợp. Nêu vì sao không xóa hai asset line hoặc post điều chỉnh 240 trong SAP. Cần sửa cách tính và giữ khóa/phạm vi nào?

## 13. Tự đối chiếu

### Đối chiếu Bài 1

| Câu | Kết luận | Lý do |
|---|---|---|
| 1 | Sai | Dữ liệu tích hợp không thay việc chọn đúng phạm vi/measure và kiểm tra hoàn tất |
| 2 | Sai | Có thể khác loại giá trị hoặc kỳ; phải xác minh posting cần làm |
| 3 | Sai | Hai sai gross có thể bù ở NBV |
| 4 | Đúng | Khoản đang chuyển cần chứng minh và theo dõi, không ép về 0 |
| 5 | Sai | Nợ/Có mở có thể bù tổng nhưng chưa clearing |
| 6 | Đúng | Trạng thái tại key date khác trạng thái hiện tại |
| 7 | Sai | Các valuation là những góc nhìn của cùng tập tài sản |
| 8 | Đúng | Lỗi selection/tổng hợp không tự là nghiệp vụ kế toán thiếu |

### Đối chiếu Bài 2

~~~text
APC cuối = 900 + 150 - 200 = 850
Lũy kế cuối = 300 + 90 + 15 - 80 = 325
NBV cuối = 850 - 325 = 525
~~~

Cầu nối NBV:

~~~text
NBV đầu = 900 - 300 = 600
NBV retirement = 200 - 80 = 120
NBV cuối = 600 + 150 - 120 - 90 - 15 = 525
~~~

Ordinary accumulated cuối là 300 + 90 - 80 = 310. Unplanned account cuối 15. Tổng 325.

Nếu bỏ unplanned account, G/L selection báo NBV 850 - 310 = 540, cao hơn 15 so với 525. Theo dữ kiện, khoản 15 đã post nên sửa account selection; không post thêm 15.

### Đối chiếu Bài 3

APC G/L cao hơn AA 15; accumulated G/L cũng cao hơn 15. NBV difference bằng 0 nhưng chưa đủ kết luận.

Kiểm tra cùng asset/account/class scope, ledger/area/currency, kỳ và posted status; drill-down các journal tạo gross difference và quan hệ nguồn. Cũng xem cách bảng làm việc tổng hợp có lặp hoặc bỏ dòng không.

Chưa đủ cơ sở post hai điều chỉnh 15. Nếu khác selection, đó sẽ là bút toán mới không có nghiệp vụ.

### Đối chiếu Bài 4

~~~text
Accumulated tại 30/09 = 60 + 45 = 105
NBV tại 30/09 = 300 - 105 = 195

Accumulated dự kiến cuối năm = 60 + 60 = 120
NBV dự kiến cuối năm = 300 - 120 = 180
~~~

Chênh 15 giữa 195 và 180 là ba tháng kế hoạch còn lại theo dữ kiện. Đã post đủ 9 tháng nên không post thêm 15 vào 30/09 chỉ để actual bằng kế hoạch cuối năm.

Cần so cùng kỳ/measure và kiểm tra journal/log đúng phạm vi, không chỉ cùng asset number.

### Đối chiếu Bài 5

Sau các khoản đã hoàn tất:

~~~text
Main = 1.500 - 250 + 120 = 1.370
OUT = -70
IN = +30
Tổng có dấu = 1.370 - 70 + 30 = 1.330
~~~

Statement:

~~~text
1.500 - 250 + 120 - 4 + 1 = 1.367
~~~

Cầu nối lớp main:

~~~text
Main sau fee/lãi = 1.370 - 4 + 1 = 1.367 = Statement
~~~

Cầu nối bộ account có tiền đang chuyển:

~~~text
Statement điều chỉnh = 1.367 + 30 - 70 = 1.327
Sổ điều chỉnh = 1.330 - 4 + 1 = 1.327
~~~

Sau post đúng kỳ, main Nợ 1.367, OUT Có 70 và IN Nợ 30, tổng Nợ 1.327. Không xóa clearing chỉ để có 0; khoản 70/30 còn đang chuyển có bằng chứng và phải được theo dõi tới giải quyết.

### Đối chiếu Bài 6

Danh sách open hiện tại không đủ cho key date 30/09. Payment 20 chưa clearing tại ngày chốt nên phải có trong open items lịch sử theo phạm vi phù hợp.

Kiểm tra document FI 25/09, reference, bank execution/statement 03/10, posting date và clearing document/date. Không dùng kết quả không có dòng sau 03/10 để chứng minh tháng 9 không có khoản đang chuyển.

### Đối chiếu Bài 7

Tổng có dấu là 50 - 50 = 0. Nhưng chưa có cơ sở ghép hai giao dịch khác tài khoản.

Cần account identity, company code, currency, payment/receipt source, reference, statement và bằng chứng có hay không chuyển nội bộ. Nếu không cùng quan hệ nghiệp vụ, tìm đối ứng đúng cho từng dòng; không clearing chỉ dựa vào amount.

### Đối chiếu Bài 8

Cộng header lặp ba lần tạo 120 × 3 = 360, cao hơn đúng 120 là 240. Tổng asset line vẫn 50 + 40 + 30 = 120.

Ba asset line đều hợp lệ theo đề. Không xóa hai dòng hoặc sửa SAP bằng journal 240 cho một lỗi ghép/tổng hợp bên ngoài.

Cần cộng amount ở cấp line phù hợp hoặc header một lần theo khóa đúng. Giữ company code, fiscal year, document number, item và ledger/currency khi liên quan; xác định quan hệ một-nhiều trước tổng hợp. Không deduplicate theo riêng số tiền.

## 14. Kết quả cần bàn giao

Một hồ sơ đối chiếu đủ rõ gồm scope, nguồn và selection, cầu nối số đầu–biến động–số cuối, những document giải thích phần lệch và trạng thái xử lý. Khoản còn chờ phải có reference, owner và bước tiếp; chênh chưa rõ phải được ghi đúng là chưa rõ.

Trong ca tài sản, kết quả posted là APC 620, lũy kế 210, NBV 410 và khớp đúng bộ G/L. Trong ca ngân hàng, sau post fee/lãi đúng kỳ, main 1.877 khớp statement; OUT 90 và IN 40 còn đang chuyển hợp lệ, tạo tổng sổ điều chỉnh 1.827. Hai kết quả này cần được giữ riêng, cùng với bằng chứng cho từng phạm vi và giao dịch.

