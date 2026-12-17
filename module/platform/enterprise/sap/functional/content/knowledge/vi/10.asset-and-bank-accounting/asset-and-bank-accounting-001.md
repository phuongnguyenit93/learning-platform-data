# Dữ liệu asset master, asset class và quy tắc xác định tài khoản

Một tài sản có mô tả đúng chưa đủ để được ghi nhận đúng trên sổ cái. Chọn sai asset class có thể đưa nguyên giá vào sai nhóm tài khoản; chọn đúng class nhưng sai thời gian sử dụng lại làm khấu hao sai; khấu hao đúng tổng tiền nhưng gán sai cost center vẫn làm báo cáo chi phí lệch.

Bài học này thuộc module SAP_FUNCTIONAL, tập trung vào cấu hình và kiểm chứng mối liên hệ giữa dữ liệu chủ tài sản, phân loại tài sản và xác định tài khoản. Mục tiêu là lần được từ một asset cụ thể tới dữ liệu điều khiển và bút toán thực tế, không chỉ nhớ tên màn hình.

Các mã công ty, asset class, tài khoản và số tiền trong bài là **dữ liệu giả định phục vụ học tập**. Chúng không phải hệ thống tài khoản bắt buộc hoặc kết quả đã chạy SAP. Mọi quy tắc vốn hóa, thời gian sử dụng và cách định giá phải theo thiết kế được phê duyệt cho doanh nghiệp.

Sau bài học, người học cần:

- Phân biệt asset master, asset class, account determination key và tài khoản G/L.
- Đọc được dữ liệu nhận diện, dữ liệu theo thời gian và dữ liệu định giá của một tài sản.
- Giải thích chuỗi xác định tài khoản cho nguyên giá, khấu hao lũy kế và chi phí khấu hao.
- Kiểm chứng tài sản ở đúng ledger/valuation, tiền tệ và kỳ.
- Xác định đúng nơi cần sửa khi sai class, tài khoản, điều khoản khấu hao hoặc cost center.

## 1. Bốn đối tượng không được dùng lẫn

| Đối tượng | Vai trò | Ví dụ học tập |
|---|---|---|
| Asset master | Hồ sơ của một tài sản hoặc thành phần tài sản được quản lý | Máy đóng gói A, có số tài sản do hệ thống cấp |
| Asset class | Nhóm điều khiển phân loại, số tài sản, bố cục trường và các mặc định | ZMACH — máy móc, nhãn giả định |
| Account determination key | Khóa nối class với tập tài khoản trong cấu hình | ZMAC |
| G/L account | Tài khoản sổ cái nhận tác động của nghiệp vụ | NG-MAY, HM-MAY, CP-KH-MAY, đều là ký hiệu |

Asset number không phải G/L account. Hàng trăm máy có thể cùng ghi nhận vào một tài khoản nguyên giá nhưng vẫn có số, lịch sử và giá trị riêng. Account determination key cũng không phải số tài khoản: nó chọn tập quy tắc gán tài khoản phù hợp.

SAP mô tả asset class là mắt xích nối asset master với G/L qua account determination, đồng thời kiểm soát number range và screen layout. Các mặc định phục vụ định giá cần được kiểm tra cùng class. [SAP Learning – Managing Asset Classes](https://learning.sap.com/courses/configuring-asset-classes-and-creating-master-data-for-asset-accounting/managing-asset-classes_ab871bf8-f262-4409-b667-fcfddc7609ed)

### Chuỗi đối chiếu khái quát

> Company code và chart of accounts  
> + Asset master thuộc asset class  
> → Account determination key  
> + Phạm vi định giá/ledger và loại nghiệp vụ  
> → Vai trò tài khoản cần dùng  
> → G/L account thực tế  
> → Journal entry và giá trị asset.

Chuỗi trên giúp tổ chức kiểm tra. Tên bảng cấu hình và chiều định giá cụ thể phụ thuộc mô hình SAP đang dùng. Không suy ra chỉ cần biết tên class là đủ dự đoán mọi dòng kế toán của một nghiệp vụ.

## 2. Xác nhận mô hình Asset Accounting trước khi đọc cấu hình

Các hệ thống SAP S/4HANA có thể sử dụng mô hình Asset Accounting và cách tổ chức cấu hình khác nhau. Tài liệu theo depreciation area/chart of depreciation và tài liệu theo valuation view/Universal Parallel Accounting không nên được ghép thành một hướng dẫn thao tác duy nhất.

### 2.1. Những thông tin cần ghi

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Edition/release | Đang dùng Public Edition, Private Edition hay on-premise, release nào? |
| Mô hình định giá | Hệ thống có Universal Parallel Accounting hoặc mô hình cấu hình mới tương ứng không? |
| Company code | Tài sản thuộc công ty nào? |
| Chart of accounts | Hệ thống tài khoản hoạt động nào đang áp dụng? |
| Ledger/accounting principle | Đang kiểm tra giá trị theo nguyên tắc và ledger nào? |
| Depreciation area/valuation view | Mã thực tế và ý nghĩa được thiết kế là gì? |
| Công cụ | Ứng dụng quản lý tài sản và configuration activity nào được cấp? |

SAP nêu Universal Parallel Accounting có cấu trúc dữ liệu, cấu hình và logic ghi sổ Asset Accounting khác, trong đó valuation view được gắn với accounting principle. Các khoản tiền tệ song song cũng không được tổ chức giống mô hình area tiền tệ truyền thống. [SAP Help – Universal Parallel Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/e55549ee96814207af9232a7688dd64a/9dcffed7a95741f9abe0db8bfd8a7f81.html?locale=en-US&state=PRODUCTION&version=2025.1_UPA)

Bài học không yêu cầu bật hoặc chuyển đổi mô hình kế toán. Khi thực hành, dùng đúng mô hình đã triển khai và xác nhận thuật ngữ tương ứng.

### 2.2. Không coi mã area là tên chuẩn kế toán

Mã 01, 15 hoặc 32 có thể xuất hiện trong tài liệu và hệ thống mẫu. Chúng không tự chứng minh ý nghĩa “local”, “tax” hay “IFRS” trong mọi triển khai. Phải đọc cấu hình và nguyên tắc kế toán được gán.

Trong bài, hai phạm vi định giá được gọi là **LOCAL** và **GROUP** để mô tả mục tiêu học tập. Đây là nhãn nghiệp vụ, không phải khóa depreciation area/valuation view cần nhập nguyên văn vào SAP.

### 2.3. Depreciation key và depreciation profile

Nếu hệ thống dùng depreciation key, kiểm tra key và phương pháp/điều khiển kỳ liên quan. Một số phiên bản Public Edition có tùy chọn depreciation profile khi tính năng tương ứng được kích hoạt; vì vậy không khẳng định mọi release đều cho phép tạo/sửa key theo cùng cách. [SAP Help – Using Configuration Options](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/227f0f8f970a44f88d6c1b875971c306.html)

Điều cần chứng minh vẫn là điều khoản thực tế trên asset phù hợp thiết kế và tạo kết quả mong đợi, dù tên đối tượng cấu hình là key hay profile.

## 3. Cấu trúc dữ liệu asset master

### 3.1. Nhận diện tài sản

SAP tổ chức asset master gồm dữ liệu tổng quát và dữ liệu phục vụ tính giá trị; các nhóm có thể gồm mô tả, nhận diện, phân bổ, dữ liệu theo thời gian, nguồn gốc và thông số khấu hao. [SAP Help – Asset Master Record](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/67e323b7117e4c91869c258933f47182/2decd253913e4608e10000000a174cb4.html?locale=en-us)

Một hồ sơ nhận diện nên đủ để nối tài sản kế toán với hiện vật và chứng từ mua:

| Nhóm | Ví dụ dữ liệu | Ý nghĩa kiểm chứng |
|---|---|---|
| Khóa quản lý | Company code, main asset number, subnumber | Xác định đúng hồ sơ trong hệ thống |
| Phân loại | Asset class, account determination hiển thị | Lần tới quy tắc và tập tài khoản |
| Mô tả | Tên máy, chức năng, quy cách | Người sử dụng và kế toán cùng hiểu tài sản |
| Hiện vật | Serial number, inventory number, plant/location nếu áp dụng | Đối chiếu nhãn, kiểm kê và nơi sử dụng |
| Nguồn gốc | Supplier, PO, invoice hoặc thông tin nguồn phù hợp | Nối master với nghiệp vụ đầu tư/mua sắm |
| Trạng thái | Chưa có giá trị, đã vốn hóa, block acquisition hoặc trạng thái tương ứng | Biết hồ sơ có thể nhận nghiệp vụ nào |

Không xác định tài sản chỉ bằng description. Hai máy cùng tên có thể khác serial, địa điểm và số tài sản. Ngược lại, đổi tên mô tả không tự thay nguyên giá hoặc tài khoản đã ghi nhận.

### 3.2. Main number và subnumber

Số tài sản có thể gồm main number và subnumber. Subnumber cho phép quản lý thành phần hoặc lần đầu tư theo thiết kế, đồng thời giữ quan hệ với tài sản chính. Không dùng subnumber như một mã tồn kho hoặc một cách nhân bản nguyên giá tùy ý.

SAP mô tả các lựa chọn đánh số nội bộ/ngoại bộ và number range của asset master. Number range quản lý nhận diện, không quyết định thời gian sử dụng hoặc tài khoản chi phí khấu hao. [SAP Learning – Explaining the Components of an Asset Class](https://learning.sap.com/courses/configuring-asset-accounting-in-sap-s4hana/explaining-the-components-of-an-asset-class)

Khi tạo từ reference/main asset, kiểm tra các trường nào được copy, trường nào cần riêng. Không mặc định mọi subasset độc lập ở mọi nhóm dữ liệu; maintenance level và screen layout có thể điều khiển việc kế thừa.

### 3.3. Dữ liệu theo thời gian

Cost center hoặc các phân bổ tổ chức liên quan có thể thay đổi theo khoảng hiệu lực. Cần tạo/kiểm tra time interval để biết tài sản thuộc đối tượng nào tại ngày cần xem, thay vì ghi đè làm mất ý nghĩa lịch sử.

SAP Learning mô tả cost center được quản lý theo khoảng thời gian; một asset chỉ có một cost center trong một interval của mô hình được nêu. Tạo interval mới giúp theo dõi chuyển đổi và đọc đúng phân bổ tại từng thời điểm. [SAP Learning – Making Changes to Asset Master Data](https://learning.sap.com/courses/asset-accounting-processes/making-changes-to-asset-master-data_ec0e32bb-535c-40f0-bd79-167d99a59273)

Một lần kiểm chứng phải giữ ngày hiệu lực, không chỉ giá trị “hiện tại”. Nếu tài sản chuyển bộ phận từ 01/08, đọc cost center hiện tại để giải thích chi phí tháng 07 có thể dẫn đến kết luận sai.

## 4. Asset class kiểm soát những gì?

### 4.1. Phân loại theo mục tiêu kế toán và quản lý

Asset class có thể phân nhóm máy móc, nhà cửa, phương tiện, nội thất, tài sản đang xây dựng hoặc tài sản giá trị thấp theo thiết kế. Việc phân loại cần dựa trên chính sách và mục tiêu báo cáo, không dựa duy nhất vào tên hàng hoặc giá mua.

Các tài sản khác thời gian sử dụng không nhất thiết luôn phải thuộc hai class khác nhau. Ngược lại, hai loại tài sản cần trình bày khác trên báo cáo có thể cần hai class dù dùng một số điều khoản giống nhau.

Class là đối tượng điều khiển, vì vậy tạo thêm class phải có mục tiêu rõ: khác tài khoản, bố cục dữ liệu, cách đánh số, quy tắc định giá hoặc nhu cầu phân tích đã được thiết kế.

### 4.2. Number range và screen layout

| Thiết lập class | Tác động | Phép kiểm tra |
|---|---|---|
| Number range | Cách cấp/nhập số asset | Tạo thử được số hợp lệ, không trùng hoặc sai phạm vi |
| Screen layout | Trường bắt buộc, tùy chọn, chỉ đọc hoặc ẩn | Những dữ liệu quan trọng phải được thu đúng chỗ |
| Maintenance level | Quan hệ duy trì dữ liệu main/subasset trong phạm vi áp dụng | Copy hoặc thay đổi đúng mức được thiết kế |
| Account determination key | Chọn tập tài khoản G/L | Truy vết nguyên giá/khấu hao đúng |
| Mặc định định giá | Đề xuất useful life, phương pháp và các tham số | Mặc định đúng theo từng phạm vi định giá |

Screen layout điều khiển dữ liệu master. Nó không thay thế field status của tài khoản và quy tắc bắt buộc khi ghi sổ. Nếu tạo master thành công nhưng acquisition lỗi trường bắt buộc, phải kiểm tra cả luồng chứng từ và account assignment, không chỉ master layout.

### 4.3. Một class không tương đương một G/L duy nhất

Một class có thể cần nhiều tài khoản cho nguyên giá, khấu hao lũy kế, chi phí khấu hao, thanh lý và các nghiệp vụ khác. Hai class cũng có thể dùng cùng account determination nếu thiết kế muốn chung nhóm tài khoản.

SAP Learning nêu account determination có thể được dùng cho nhiều asset class và được duy trì theo chart of accounts. Vì vậy quan hệ class–tài khoản không phải quy tắc một đối một. [SAP Learning – Managing Asset Classes](https://learning.sap.com/courses/configuring-asset-classes-and-creating-master-data-for-asset-accounting/managing-asset-classes_ab871bf8-f262-4409-b667-fcfddc7609ed)

Nếu báo cáo cần tách hai class nhưng cùng G/L, cần xác nhận báo cáo nào dựa theo class, báo cáo nào dựa theo tài khoản. Không tạo tài khoản riêng chỉ vì nghĩ mỗi asset class bắt buộc có một tài khoản duy nhất.

## 5. Chuỗi account determination

### 5.1. Khóa và vai trò tài khoản

Trong cơ chế FI-AA được tài liệu SAP mô tả, company code xác định chart of accounts; account determination key của class cùng depreciation area và transaction type giúp chọn tài khoản phù hợp. Ở mô hình mới, cần đọc các chiều định giá tương ứng trong cấu hình đang dùng. [SAP Help – Account Determination](https://help.sap.com/docs/SAP_ERP/b350210eef6443b6bb3a155840ff905c/daad455208a26f67e10000000a441470.html)

Khi kiểm tra, lập bảng theo **vai trò tài khoản**, không chỉ sao chép một danh sách số:

| Vai trò | Câu hỏi |
|---|---|
| Acquisition and production cost — APC | Nguyên giá được ghi nhận vào tài khoản tài sản nào? |
| Accumulated depreciation | Hao mòn/khấu hao lũy kế được ghi nhận ở đâu? |
| Depreciation expense | Chi phí khấu hao đi vào tài khoản nào? |
| Write-up/unplanned depreciation nếu thuộc phạm vi | Điều chỉnh giá trị dùng tài khoản nào? |
| Retirement/clearing/gain or loss | Khi thanh lý, luồng dùng những tài khoản nào? |
| Technical/offsetting account | Có tài khoản trung gian hoặc đối ứng nào của luồng tích hợp không? |

Tài khoản cần dùng phụ thuộc loại nghiệp vụ. Test acquisition thành công không chứng minh đã thiết lập đủ tài khoản khấu hao hoặc thanh lý.

### 5.2. Tài khoản G/L phải tồn tại và phù hợp

Chọn đúng số tài khoản trong mapping mới chỉ là một lớp. Còn phải kiểm tra tài khoản đã được tạo/mở rộng cho company code, đúng loại, trạng thái, currency và điều kiện account assignment của nghiệp vụ.

Đối với tài khoản đối chiếu tài sản, bút toán được cập nhật qua nghiệp vụ asset. SAP Learning nhấn mạnh không ghi trực tiếp vào các reconciliation account của luồng mua tài sản để thay thế xử lý qua asset. [SAP Learning – Posting Acquisitions for Fixed Assets](https://learning.sap.com/courses/asset-accounting-processes/posting-acquisitions-for-fixed-assets_f46e3701-cae3-4f11-b63c-deb74d1dd2f5)

Nếu acquisition không xác định được tài khoản, không đổi tài khoản thành loại cho phép hạch toán thủ công hoặc ghi một journal entry bù để làm số G/L khớp. Cần sửa đúng dữ liệu/cấu hình được phép và kiểm tra lại luồng.

### 5.3. Tài khoản chi phí khác đối tượng chịu phí

“Chi phí khấu hao máy” là G/L expense account. “Bộ phận đóng gói” hoặc CC-PACK là đối tượng phân bổ chi phí. Chọn đúng một phía không đảm bảo phía kia đúng.

Trong kiểm thử khấu hao cần đối chiếu đồng thời expense G/L và cost center hoặc đối tượng CO được thiết kế. Không tạo asset class cho từng cost center chỉ để phân biệt nơi chịu phí nếu mô hình hiện tại đã giải quyết bằng account assignment.

## 6. Dữ liệu định giá và điều khoản khấu hao

### 6.1. Mỗi phạm vi định giá cần được đọc riêng

Depreciation area cho phép tính và theo dõi các giá trị khác nhau của một asset cho các mục đích định giá. Useful life, depreciation key và các tham số có thể được xác định ở class rồi kiểm tra/duy trì ở asset theo quy tắc. [SAP Help – Depreciation Areas](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/67e323b7117e4c91869c258933f47182/4c004352f770aa1ae10000000a445394.html)

Tại từng phạm vi, kiểm tra:

- Có được áp dụng cho asset không?
- Accounting principle/ledger và currency đang xem là gì?
- Phương pháp hoặc key/profile, useful life và đơn vị năm/kỳ là gì?
- Ngày bắt đầu, residual/scrap value và điều khoản khác có đúng không?
- Đây là planned value hay posted value?
- Có ghi vào G/L trong mô hình này không, và ghi theo cách nào?

Không mặc định mọi area đều tạo cùng một loại G/L posting. Cũng không cộng giá trị LOCAL và GROUP thành tổng nguyên giá doanh nghiệp: chúng là các cách nhìn định giá song song.

### 6.2. Default không phải bằng chứng dữ liệu cuối cùng đúng

Class có thể đề xuất useful life, nhưng asset cụ thể vẫn cần được đọc lại. Tạo từ reference, migration hoặc thay đổi có thể dẫn tới giá trị khác kỳ vọng.

Nếu class đề xuất 5 năm nhưng asset có 4 năm trong LOCAL, phải xác định đó là ngoại lệ được phê duyệt hay dữ liệu sai. Không kết luận “class đúng nên mọi asset trong class đều đúng”.

Khi đổi default của class, không mặc định toàn bộ master và chứng từ đã tồn tại được viết lại. Cần xác định đối tượng bị tác động và cách thay đổi được hỗ trợ trước khi áp dụng.

### 6.3. Các ngày có ý nghĩa khác nhau

| Ngày | Mục đích đối chiếu |
|---|---|
| Document date | Ngày chứng từ nguồn |
| Posting date | Kỳ ghi sổ kế toán |
| Asset value date | Ngày giá trị nghiệp vụ xét từ FI-AA |
| Capitalization date | Thông tin vốn hóa theo luồng và dữ liệu thực tế |
| Depreciation start | Mốc bắt đầu tính khấu hao theo điều khoản/điều khiển kỳ |
| Ngày hiệu lực account assignment | Xác định đối tượng tổ chức theo khoảng thời gian |

SAP mô tả asset value date và period control có ảnh hưởng tới kỳ bắt đầu tính khấu hao. Không lấy posting date làm bằng chứng duy nhất cho khấu hao bắt đầu kỳ nào. [SAP Help – Dates in Asset Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/9736dd51e2193946e10000000a44538d.html)

Bài dùng ngày đầu tháng và quy tắc toàn tháng rõ ràng trong ví dụ để cô lập phép tính. Nếu môi trường tính theo ngày, nửa kỳ hoặc quy tắc khác, phải lập lại kỳ vọng.

## 7. Bộ dữ liệu học tập để kiểm chứng chuỗi xác định tài khoản

Ca A giả định doanh nghiệp mua một máy đóng gói. Không có PRACTICE_CONTEXT được cung cấp cho bài; các số sau chỉ là ví dụ tự chứa.

| Thuộc tính | Dữ liệu giả định |
|---|---|
| Company code | AA01 |
| Chart of accounts | ZCOA |
| Asset class | ZMACH — máy móc |
| Account determination key | ZMAC |
| Asset | Máy đóng gói A; số main/sub do sandbox cấp |
| Inventory number/serial | INV-M01/SER-M01, mã thử |
| Đối tượng chịu phí | CC-PACK |
| Nơi sử dụng | Khu đóng gói, dữ liệu thử |
| Ngày mua/ghi sổ/asset value date dự kiến | 01/07/2026 |
| APC vốn hóa trong cả LOCAL và GROUP | 120.000.000 VND |
| LOCAL | Đường thẳng 5 năm = 60 tháng |
| GROUP | Đường thẳng 4 năm = 48 tháng |
| Giá trị còn lại cuối thời gian sử dụng | 0 |
| Quy tắc kỳ minh họa | Bắt đầu từ 01/07; mỗi tháng đủ bằng nhau |
| Phạm vi lược bỏ | Không thuế, phí ngoài nguyên giá, ngoại tệ, khấu hao đặc biệt, thanh lý |

Các nhãn tài khoản mong đợi:

| Vai trò | Ký hiệu học tập |
|---|---|
| Nguyên giá máy móc | NG-MAY |
| Khấu hao lũy kế máy móc | HM-MAY |
| Chi phí khấu hao máy móc | CP-KH-MAY |
| Tài khoản kỹ thuật mua tích hợp nếu luồng áp dụng | KT-MUA-TS |
| Nhà cung cấp | SUP-M01 qua tài khoản đối chiếu phải trả phù hợp |

Ký hiệu trên không phải số tài khoản hợp lệ cần nhập vào SAP. Khi thực hành, ánh xạ sang G/L thực tế và xác nhận loại tài khoản. Cùng nguyên tắc định giá có thể dùng chung các G/L trong các ledger khác nhau hoặc dùng các G/L khác nhau theo thiết kế; bài không bắt buộc một cách duy nhất.

### 7.1. Tách kỳ vọng tài khoản khỏi kỳ vọng số tiền

Hai kiểm tra phải độc lập:

- **Tài khoản:** acquisition vào NG-MAY; khấu hao vào CP-KH-MAY/HM-MAY theo phạm vi.
- **Giá trị:** APC 120.000.000; LOCAL 2.000.000 mỗi tháng; GROUP 2.500.000 mỗi tháng theo giả định.

Nếu G/L đúng nhưng useful life GROUP bị copy thành 5 năm, account determination có thể vẫn đúng trong khi giá trị GROUP sai. Nếu số khấu hao LOCAL 2.000.000 đúng nhưng đi vào expense G/L của phương tiện, số tiền đúng không cứu được phân loại tài khoản sai.

### 7.2. Tách kỳ vọng chi phí khỏi số phải trả

SUP-M01 có thể nhận nghĩa vụ phải trả 120.000.000 theo hóa đơn giả định. Việc ghi nhận khấu hao các tháng sau không làm tăng thêm invoice của nhà cung cấp.

Nguyên giá và khấu hao là dữ liệu Asset Accounting; phải trả thuộc FI-AP. Dù chúng liên kết ở acquisition, không dùng cùng một account determination của asset để giải thích mọi tài khoản thuế, nhà cung cấp hoặc ngân hàng phát sinh trong toàn quy trình.

## 8. Đọc cấu hình theo từng bước và tạo asset master

### 8.1. Truy từ class tới G/L

Trong môi trường được phép, ghi lại:

1. ZMACH có tồn tại và được phép dùng trong AA01 theo thiết kế không?
2. Number range và screen layout đang gán là gì?
3. Account determination key thực tế có phải ZMAC không?
4. Mặc định LOCAL/GROUP tương ứng với ledger/accounting principle nào?
5. ZCOA cùng các chiều định giá đang dùng gán tài khoản nào cho APC và depreciation?
6. Các G/L được gán có tồn tại và phù hợp company code không?

Public Edition có configuration activity riêng để định nghĩa account determination và gán G/L. Tài liệu SAP nêu Define Account Determination (102626) và Assign G/L Accounts (102622); cần xác nhận khả năng và tên activity của release thực hành. [SAP Help – Using Configuration Options](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/227f0f8f970a44f88d6c1b875971c306.html)

Nếu chỉ có quyền đọc, giữ kết quả ở mức đối chiếu cấu hình. Không tạo bản sao class hoặc đổi tài khoản để có hình minh họa nếu phạm vi thực hành chưa yêu cầu.

### 8.2. Tạo master chưa phải ghi nhận nguyên giá

Nhập đúng class, company code, mô tả, inventory/serial và account assignment. Kiểm tra từng phạm vi định giá trước khi lưu.

Sau khi lưu master, cần có số tài sản và dữ liệu đúng. Chưa được kết luận APC đã tăng 120.000.000 chỉ vì có asset number. Giá trị phải được tạo bởi nghiệp vụ acquisition hoặc chuyển số liệu phù hợp sau đó.

Manage Fixed Assets cho phép quản lý master và xem các chỉ số như APC, khấu hao lũy kế, net book value; cần phân biệt phần dữ liệu master với các giá trị giao dịch. [SAP Help – Manage Fixed Assets](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/aec7ecb2ee11437bbbc2041572be9612.html?locale=ja-JP&state=PRODUCTION&version=2608.500)

Kết quả kỳ vọng ngay sau tạo master của ca A, trước acquisition:

| Tiêu chí | Kỳ vọng |
|---|---|
| Asset number | Có số nhận diện hợp lệ |
| Company code/class | AA01/ZMACH hoặc ánh xạ thử đã xác nhận |
| Dữ liệu định giá | LOCAL 5 năm; GROUP 4 năm; phương pháp/điều khiển kỳ đúng |
| Cost center | CC-PACK trong khoảng hiệu lực được thiết kế |
| APC thực tế đã ghi sổ | Chưa có acquisition 120.000.000 |
| Chứng từ phải trả của SUP-M01 | Chưa được suy ra từ thao tác tạo master |

Nếu master có giá trị ngay, kiểm tra có phải đã dùng luồng legacy transfer, copied value hoặc nghiệp vụ khác không; không đổi kỳ vọng mà bỏ qua nguồn giá trị.

### 8.3. Đọc lại dữ liệu đã lưu

Mở lại đúng asset bằng company code/main/sub. So với đầu vào, bao gồm dữ liệu bị default hoặc tự suy ra. Những trường ẩn hoặc chỉ đọc vẫn có thể có giá trị ảnh hưởng xử lý, nên cần xem bằng công cụ được hỗ trợ nếu nghi sai lệch.

Khi tạo từ reference, đặc biệt kiểm tra cost center, location, useful life và các phạm vi áp dụng. Tiết kiệm thao tác nhập không thay cho xác nhận dữ liệu của tài sản mới.

## 9. Kiểm chứng acquisition và tài khoản nguyên giá

### 9.1. Từ nghiệp vụ tới bút toán

Ca A dùng mục tiêu kinh tế giản lược:

| Ảnh hưởng thuần trong phạm vi định giá đang xét | Nợ (VND) | Có (VND) |
|---|---:|---:|
| NG-MAY/asset máy đóng gói | 120.000.000 | 0 |
| SUP-M01/phải trả | 0 | 120.000.000 |

Bảng mô tả ảnh hưởng thuần, không khẳng định mọi acquisition chỉ tạo đúng một accounting document hai dòng. Phải đọc luồng integrated/non-integrated, PO/non-PO và mô hình ledger của môi trường.

Trong integrated asset acquisition, SAP có thể tách phần nghiệp vụ nhà cung cấp và phần định giá tài sản qua technical clearing account. Các tài liệu SAP minh họa tài khoản kỹ thuật được đối ứng giữa các phần để có số dư phù hợp theo phạm vi kế toán. [SAP Help – Example 1: Acquisition, Integrated Posting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/67e323b7117e4c91869c258933f47182/fbd754c48e444954bdddd671695a9939.html)

Đối với ca đã lược bỏ thuế và khác biệt vốn hóa, nếu luồng dùng KT-MUA-TS, cần kiểm tra cả các chứng từ liên quan thay vì chỉ thấy một dòng vào clearing rồi kết luận asset chưa được ghi nhận.

### 9.2. Bằng chứng phải nối được ba điểm

| Điểm đọc | Điều cần thấy |
|---|---|
| Asset | APC 120.000.000 trong phạm vi LOCAL/GROUP đúng dữ liệu ca |
| Journal entry | Tài khoản nguyên giá đúng NG-MAY, số tiền và nhận diện asset đúng |
| Nguồn mua/phải trả | Chứng từ nhà cung cấp/PO nếu có và số tiền hợp lệ |

Một thông báo “posted” không đủ. Mở lại chứng từ, đọc account determination/class trên master và so mapping cấu hình. Nếu APC hiển thị đúng asset nhưng G/L thuộc nhóm khác, cần điều tra class/key/mapping và bộ lọc ledger.

### 9.3. Không cộng hai định giá thành hai lần mua

LOCAL có APC 120.000.000 và GROUP cũng 120.000.000 là hai góc nhìn định giá của cùng máy. Không cộng thành một máy nguyên giá 240.000.000 khi báo cáo cùng phạm vi doanh nghiệp.

Khi báo cáo nhiều ledger/currency, ghi rõ cách chọn và hiển thị. Nếu truy vấn tổng hợp cộng các dòng từ hai ledger mà không phân biệt, số gấp đôi có thể do phép tổng hợp, chưa chứng minh SAP tạo hai lần acquisition.

## 10. Kiểm chứng khấu hao để xác nhận cả tài khoản và tham số

### 10.1. Tính kỳ vọng trước khi chạy

Theo giả định đường thẳng, giá trị còn lại 0 và toàn tháng:

| Chỉ tiêu | LOCAL | GROUP |
|---|---:|---:|
| APC | 120.000.000 | 120.000.000 |
| Thời gian sử dụng | 60 tháng | 48 tháng |
| Khấu hao mỗi tháng | 2.000.000 | 2.500.000 |
| Khấu hao 6 tháng từ 07–12/2026 | 12.000.000 | 15.000.000 |
| Net book value cuối 12/2026 | 108.000.000 | 105.000.000 |

Phép tính của LOCAL: 120.000.000 / 60 = 2.000.000 mỗi tháng. GROUP: 120.000.000 / 48 = 2.500.000 mỗi tháng.

Các số trên chỉ áp dụng khi môi trường được xác nhận đúng toàn bộ giả định. Nếu có khác biệt ngày, period control, scrap value hoặc phương pháp, cần tính lại kỳ vọng trước khi kết luận lỗi.

### 10.2. Bút toán một tháng đủ kỳ

| Phạm vi | Tài khoản/đối tượng | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| LOCAL | CP-KH-MAY; CC-PACK | 2.000.000 | 0 |
| LOCAL | HM-MAY | 0 | 2.000.000 |
| GROUP | CP-KH-MAY hoặc tài khoản theo mapping GROUP | 2.500.000 | 0 |
| GROUP | HM-MAY hoặc tài khoản theo mapping GROUP | 0 | 2.500.000 |

Đọc từng ledger/phạm vi riêng. Không cộng hai expense thành 4.500.000 rồi báo đó là chi phí khấu hao của một nguyên tắc kế toán.

Nếu LOCAL và GROUP dùng cùng tài khoản nhưng khác ledger, điều này có thể đúng. Nếu thiết kế yêu cầu tài khoản khác nhau, phải kiểm tra mapping riêng. Tên tài khoản giống nhau không chứng minh ledger hoặc số tiền giống nhau.

### 10.3. Planned value khác posted value

Sau acquisition, hệ thống có thể đã tính planned depreciation. Điều đó không tự chứng minh depreciation posting đã diễn ra.

Khi kiểm chứng, lưu trạng thái/kết quả run, kỳ, ledger, số chứng từ và planned/posted values. Nếu asset hiển thị planned 2.000.000 nhưng G/L chưa có chi phí, cần xác định đã thực hiện posting chưa trước khi sửa account determination.

Tương tự, không so một báo cáo giá trị cuối năm với số posted mới tới tháng 07 mà bỏ qua phạm vi kỳ. Một phía có thể đang dự báo, phía kia đang phản ánh thực tế đã ghi sổ.

### 10.4. Ba tình huống sai độc lập

| Kết quả | Hướng kiểm tra |
|---|---|
| LOCAL khấu hao 2.500.000 thay vì 2.000.000 | Useful life/key/profile và các tham số tính; có bị dùng điều khoản GROUP không? |
| LOCAL đúng 2.000.000 nhưng expense thuộc nhóm xe | Account determination key và mapping vai trò expense |
| LOCAL đúng 2.000.000, G/L đúng nhưng cost center khác CC-PACK | Dữ liệu theo thời gian, derivation và account assignment |

Không sửa useful life để bù số tiền khi nguyên nhân là dùng sai area/ledger. Không sửa expense G/L để giải quyết sai cost center. Phải giữ ranh giới giữa tính giá trị, xác định tài khoản và phân bổ chi phí.

## 11. Thay đổi master phải xét lịch sử và tác động kế toán

### 11.1. Chuyển cost center từ 01/08

Nhánh thử mở rộng của ca A: máy được chuyển từ CC-PACK sang CC-QA có hiệu lực **01/08/2026**. Giữ nguyên APC, useful life và phương pháp trong dữ kiện. Không cộng thêm acquisition vì thay đơn vị sử dụng.

| Khoảng hiệu lực | Cost center kỳ vọng |
|---|---|
| Đến 31/07/2026 | CC-PACK |
| Từ 01/08/2026 | CC-QA |

Phép thử cần đọc đúng hai interval, kiểm tra ngày và account assignment của kỳ tương ứng. Không ghi đè giá trị cũ rồi dùng master hiện tại để giải thích mọi kỳ đã qua.

Nếu thay cost center kéo theo profit center/segment khác, tác động có thể vượt việc phân bổ chi phí tương lai. SAP có mô hình xử lý thay đổi dữ liệu liên quan bảng cân đối bằng transfer posting; cần đọc cấu hình và chứng từ tạo ra thay vì khẳng định mọi đổi master đều không có bút toán. [SAP Learning – Analyzing and Correcting Capitalized Assets](https://learning.sap.com/courses/asset-accounting-processes/analyzing-and-correcting-capitalized-assets_c3b6842c-994f-4475-b9b4-ee5c0e5ec608)

Do đó nhánh chuyển cost center phải công bố có/không đổi các đặc tính bảng cân đối liên quan. Bài không dự đoán bút toán transfer nếu chưa có dữ kiện này.

### 11.2. Chọn sai class sau khi tạo asset

Không giả định asset class hoặc account determination của asset hiện hữu là trường có thể sửa như description. SAP có KBA cho trường hợp không thể đổi các trường này bằng AS02 trong FI-AA/S/4HANA được mô tả. [SAP KBA 3374666 – Change Asset Class or Account Determination](https://userapps.support.sap.com/sap/support/knowledge/en/3374666)

Trước khi xử lý, xác định asset đã có acquisition, depreciation hoặc nghiệp vụ khác chưa. Hướng có thể phải xem xét là tạo asset đúng class và dùng quy trình chuyển/reclassification được hỗ trợ, thay vì sửa trường hoặc ghi G/L bù. Cách thực hiện phải theo phiên bản, trạng thái và phê duyệt của doanh nghiệp.

Nếu chưa có giá trị hoặc nghiệp vụ, vẫn kiểm tra chức năng cho phép và lịch sử trước khi xóa/tạo lại. Không dùng một cách sửa của ca trống làm quy trình áp dụng cho asset đã có bút toán.

### 11.3. Mapping G/L đã được dùng không phải chỉnh sửa vô hại

Đổi một G/L trong account determination dùng chung có thể tác động nhiều class và asset. Không mặc định thay đổi cấu hình sẽ tái phân loại các bút toán lịch sử.

Tài liệu Public Edition nêu các ràng buộc đổi account determination sau khi đã có posting, đặc biệt khi có depreciation hoặc giao dịch từ nguồn khác; một hướng được mô tả là class/account determination mới và transfer khi cần. Phải đọc điều kiện áp dụng trước khi thay mapping. [SAP Help – Legacy Data Transfer in Asset Accounting: FAQ](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/cb476007e11c4221b22d87b80ed18c6d.html)

Không chạy thao tác reset dữ liệu company code chỉ để sửa một phép thử nếu chưa có phạm vi và quy trình riêng cho việc đó. Bài này yêu cầu nhận diện đúng nguyên nhân và lập cách sửa có thể kiểm tra, không hướng dẫn xóa lịch sử giao dịch.

### 11.4. Tạo class riêng trong Public Edition

Khi cần class mới, phải dùng cơ chế cấu hình được hỗ trợ. SAP nêu các standard class được cung cấp trong Public Edition không được sửa/đổi tên/xóa theo cách khách hàng muốn; hướng trong KBA là copy sang customer namespace bắt đầu bằng Z. [SAP KBA 3145380 – Change, delete or rename standard asset classes](https://userapps.support.sap.com/sap/support/knowledge/en/3145380)

Không vì chỉ cần đổi description của một máy mà tạo asset class mới. Cũng không sửa standard class dùng cho nhiều tài sản để đáp ứng một ngoại lệ chưa được thiết kế.

## 12. Phân biệt tài sản thông thường, AuC và tài sản giá trị thấp

Tài sản đang xây dựng và tài sản giá trị thấp có thể có class/quy tắc riêng. Không phân loại chỉ từ giá trị mua hoặc tên “máy”, và không đưa tài sản chưa hoàn tất vào class khấu hao thông thường chỉ để acquisition chạy được.

| Nhóm cần xem xét | Câu hỏi kiểm tra |
|---|---|
| Tài sản hoàn thành đưa vào sử dụng | Đã đủ căn cứ vốn hóa, ngày và điều khoản khấu hao nào áp dụng? |
| Asset under Construction — AuC | Đang tích lũy chi phí hay đã đến bước settlement/chuyển sang asset hoàn thành? |
| Low-value asset — LVA | Chính sách và ngưỡng cấu hình nào áp dụng trong phạm vi company/valuation? |
| Thành phần/subasset | Có cần theo dõi riêng một phần tài sản và điều khoản của phần đó không? |

Trong ca A, đã giả định máy được vốn hóa 120 triệu và bắt đầu tính theo quy tắc đã nêu. Không dùng 120 triệu làm ngưỡng pháp lý xác định LVA hoặc tài sản cố định ở một quốc gia.

Một class đặc biệt có thể đòi hỏi thêm thiết lập. Ví dụ, SAP có KBA về lỗi thiếu mức tối đa LVA cho accounting principle/currency; chỉ chọn đúng tên class chưa đủ chứng minh quy tắc đặc biệt đã đầy đủ. [SAP KBA 3353776 – LVA maximum amount error](https://userapps.support.sap.com/sap/support/knowledge/en/3353776)

## 13. Bảng chẩn đoán từ biểu hiện tới lớp dữ liệu

| Biểu hiện | Kiểm tra đầu tiên | Điều không nên làm |
|---|---|---|
| Không cấp được số asset | Company code, number range, cách internal/external, class | Nhập ngẫu nhiên số ngoài phạm vi |
| Trường cần dùng bị ẩn/chỉ đọc | Screen layout, class, maintenance level và quyền | Thay dữ liệu vào một trường text khác để lách |
| Master tạo được nhưng posting lỗi | G/L company code data, field status, account assignment và luồng nguồn | Kết luận class chắc chắn sai |
| APC vào tài khoản xe thay vì máy | Asset/class/key/chart và vai trò APC | Ghi thủ công bù reconciliation account |
| Acquisition đúng, depreciation báo thiếu tài khoản | Mapping vai trò khấu hao cho phạm vi định giá | Cho rằng một test acquisition đã kiểm chứng đủ mọi tài khoản |
| Khấu hao sai số tiền | Phương pháp, useful life, ngày, scrap value, planned/posted và phạm vi | Sửa G/L để giải quyết phép tính |
| Khấu hao đúng tổng nhưng sai cost center | Interval hiệu lực, derivation và đối tượng CO | Đổi useful life để làm báo cáo bộ phận khớp |
| Hai ledger cho số khác nhau | Điều khoản và nguyên tắc định giá của mỗi ledger | Cộng hai giá trị thành một tổng nguyên giá |
| Master không có APC sau khi tạo | Đã có acquisition/legacy posting thật chưa? | Tạo asset master lần nữa để tìm số tiền |
| Có planned depreciation nhưng chưa có G/L | Đã chạy posting cho đúng kỳ/phạm vi chưa? | Thay account determination khi chưa đọc log |
| Depreciation key không hợp lệ | Chart/phạm vi định giá, default của class và key được phép | Copy key từ một quốc gia khác mà không kiểm tra |
| Đổi cost center sinh chứng từ transfer | Profit center/segment và cấu hình thay đổi liên quan bảng cân đối | Xóa chứng từ vì tưởng mọi master change đều chỉ là văn bản |
| Sửa mapping không được phép sau posting | Trạng thái giao dịch và hạn chế thay đổi của phiên bản | Tự reset dữ liệu hoặc sửa bảng cấu hình trực tiếp |

Với depreciation key không được định nghĩa trong chart đang dùng, SAP có KBA AC520 và hướng kiểm tra default theo class/valuation. Thông báo kỹ thuật cần được đọc cùng phạm vi, không chỉ tên key. [SAP KBA 3068338 – Depreciation key not defined in chart](https://userapps.support.sap.com/sap/support/knowledge/en/3068338)

Khi báo sai lệch, giữ nguyên thông báo và ghi đủ company code, asset main/sub, class, account determination, chart, ledger/area, nghiệp vụ và kỳ. Câu “tài sản hạch toán sai” chưa cho biết sai tài khoản, sai giá trị hay sai phân bổ.

## 14. Quy trình thực hành có bằng chứng

### 14.1. Trình tự đề xuất

1. Xác nhận edition/release và mô hình định giá.
2. Đọc cấu hình company code/chart/ledger và ánh xạ LOCAL/GROUP.
3. Đọc class, number range, screen layout và account determination.
4. Đối chiếu G/L theo vai trò APC/depreciation và trạng thái master tài khoản.
5. Tạo hoặc kiểm tra master dữ liệu ca A; đọc lại sau lưu.
6. Xem trước acquisition, chỉ post trong sandbox được phép.
7. Mở lại asset values và journal entry; đối chiếu từng phạm vi.
8. Kiểm tra planned/posted depreciation theo đúng giả định.
9. Nếu thực hành nhánh đổi cost center, giữ riêng dữ liệu trước/sau và hiệu lực.
10. Ghi kết luận theo từng tiêu chí, không chỉ một ô “PASS” chung.

### 14.2. Ma trận kiểm thử

| Mã | Nội dung | Kỳ vọng của ca | Thực tế |
|---|---|---|---|
| MD-01 | Tạo/đọc master | Đúng AA01, ZMACH, dữ liệu hiện vật và CC-PACK | Chưa thực hiện |
| MD-02 | Kiểm tra các trường bắt buộc | Không bỏ sót thông tin được thiết kế bắt buộc | Chưa thực hiện |
| AC-01 | Lần class tới key/G/L | Đúng tập tài khoản giả định đã ánh xạ | Chưa thực hiện |
| AC-02 | Kiểm tra acquisition | APC 120 triệu và G/L đúng trong phạm vi | Chưa thực hiện |
| AC-03 | Kiểm tra tích hợp nguồn | Nhà cung cấp/nguồn mua và các phần clearing đúng nếu áp dụng | Chưa thực hiện |
| VL-01 | Thông số LOCAL/GROUP | LOCAL 60 tháng, GROUP 48 tháng, phương pháp và ngày đúng | Chưa thực hiện |
| DP-01 | Khấu hao một tháng đủ kỳ | LOCAL 2 triệu, GROUP 2,5 triệu theo giả định | Chưa thực hiện |
| DP-02 | Tài khoản và đối tượng chi phí | Expense/accumulated G/L đúng; CC-PACK đúng kỳ | Chưa thực hiện |
| RP-01 | Đối chiếu sau 6 tháng theo kế hoạch ca | NBV LOCAL 108 triệu, GROUP 105 triệu | Chưa thực hiện |
| CH-01 | Nhánh chuyển CC từ 01/08 | Interval cũ/mới đúng; tác động liên quan được giải thích | Chưa thực hiện |

Ma trận chứa kỳ vọng học tập, không phải kết quả của một lần chạy SAP đã thực hiện. Nếu chỉ đọc tài liệu, ghi “đã xác định kỳ vọng”. Nếu đã post trong sandbox, cần số chứng từ, log và bộ lọc để chứng minh.

### 14.3. Mẫu hồ sơ

> **Mã ca và môi trường:**  
> **Edition/release, mô hình Asset Accounting:**  
> **Company code/chart of accounts:**  
> **Asset main/sub, class và account determination:**  
> **Ledger/accounting principle/area hoặc valuation view:**  
> **Ngày và kỳ đang kiểm tra:**  
> **Đầu vào và quy tắc được xác nhận:**  
> **Kỳ vọng tài khoản, số tiền và account assignment:**  
> **Kết quả thực tế và số chứng từ/log:**  
> **Bộ lọc báo cáo và planned/posted:**  
> **Sai lệch, nguyên nhân đã xác nhận hoặc việc còn phải điều tra:**  
> **Kết luận từng tiêu chí: đạt/chưa đạt/chưa thực hiện.**

Kết quả ở một ledger không thay cho kiểm chứng ledger khác. Kết quả tài khoản APC cũng không thay cho tài khoản depreciation. Tập bằng chứng phải bám đúng các nghiệp vụ nằm trong phạm vi kiểm thử.

## 15. Bài tập tự kiểm chứng

Các bài dưới đây là tình huống độc lập hoặc biến thể được nêu rõ của ca A. Không cộng acquisition của các bài vào một tài sản chung.

### Bài 1 — Lần từ asset tới G/L

Máy đóng gói được tạo đúng company code nhưng thuộc class phương tiện; acquisition 120 triệu vào tài khoản nguyên giá xe. Description vẫn là “Máy đóng gói A”.

1. Description đúng đã đủ chứng minh master đúng chưa?
2. Cần lần theo những đối tượng nào?
3. Vì sao không ghi một journal entry thủ công bù giữa hai reconciliation account để coi là đã sửa toàn bộ?

### Bài 2 — Đúng tài khoản nhưng sai khấu hao

Class và key đúng. LOCAL có useful life 60 tháng, nhưng GROUP bị lưu 60 tháng thay vì 48. APC cả hai là 120 triệu, quy tắc toàn tháng và residual value 0.

1. GROUP đang được tính mỗi tháng bao nhiêu?
2. Chênh lệch so kỳ vọng mỗi tháng là bao nhiêu?
3. Sau 6 tháng, NBV GROUP theo dữ liệu sai và theo kỳ vọng lần lượt bao nhiêu?
4. Đây có nhất thiết là lỗi account determination không?

### Bài 3 — Hai class chung một key

Doanh nghiệp có class “Máy đóng gói” và “Máy kiểm tra”, cùng dùng ZMAC và cùng một tập G/L. Hai class vẫn được tách trên báo cáo asset theo nhu cầu quản lý.

1. Cấu trúc này có tự động là lỗi vì không có G/L riêng cho mỗi class không?
2. Cần kiểm tra mục tiêu báo cáo và điều khiển nào?
3. Nếu thay ZMAC, phạm vi ảnh hưởng cần xem gồm gì?

### Bài 4 — Master đã có số nhưng chưa có giá trị

Người học lưu thành công asset master, thấy asset number nhưng APC bằng 0. Chưa thực hiện acquisition hoặc legacy posting.

1. Có đủ cơ sở kết luận account determination sai không?
2. Cần làm rõ sự khác biệt giữa master và giao dịch nào?
3. Bằng chứng gì cần có để kết luận APC 120 triệu đã ghi nhận?

### Bài 5 — Chuyển bộ phận từ 01/08

CC-PACK áp dụng đến 31/07, từ 01/08 chuyển CC-QA. Người dùng ghi đè cost center thành CC-QA mà không giữ khoảng hiệu lực mong muốn.

1. Vấn đề kiểm chứng lịch sử là gì?
2. Cần lưu dữ liệu trước/sau thế nào?
3. Có thể khẳng định thay đổi cost center luôn không tạo bút toán không?

## 16. Gợi ý đối chiếu bài tập

### Bài 1

Description đúng chưa đủ. Cần lần asset → asset class → account determination key → mapping theo chart/phạm vi định giá/nghiệp vụ → G/L thực tế.

Một bút toán thủ công ở G/L không tự sửa class, asset values, lịch sử hoặc điều khoản của asset. Reconciliation account phải được xử lý qua nghiệp vụ được hỗ trợ. Cách sửa phụ thuộc tài sản đã có posting và trạng thái gì; có thể cần asset đúng class và transfer/reclassification được phê duyệt.

### Bài 2

GROUP theo dữ liệu sai: **120.000.000 / 60 = 2.000.000 VND/tháng**. Kỳ vọng đúng: **2.500.000 VND/tháng**, thiếu **500.000 VND mỗi tháng**.

Sau 6 tháng, NBV theo dữ liệu sai là **108.000.000**, theo kỳ vọng là **105.000.000**, chênh **3.000.000 VND**.

Đây là sai lệch tham số định giá trong dữ kiện. Account determination có thể vẫn đúng; cần đọc G/L riêng trước khi kết luận.

### Bài 3

Không tự động là lỗi. Nhiều class có thể dùng chung key nếu thiết kế muốn chung tài khoản và vẫn phân tích được class bằng báo cáo phù hợp.

Cần xem mục tiêu bảng cân đối, báo cáo asset, screen layout, number range, mặc định định giá và nhu cầu riêng của hai nhóm. Thay key/mapping dùng chung cần xem mọi class, company code/chart và asset/nghiệp vụ đang dùng, cùng các hạn chế sau posting.

### Bài 4

Chưa có căn cứ kết luận mapping sai. Tạo master là tạo dữ liệu nhận diện/điều khiển; acquisition hoặc nghiệp vụ chuyển số liệu phù hợp mới tạo giá trị theo nguồn.

Cần chứng từ acquisition đã posted, asset values đúng phạm vi 120 triệu và journal entry vào G/L mong đợi; nếu luồng có nhà cung cấp/clearing thì phải nối được các phần đó.

### Bài 5

Ghi đè có thể làm người kiểm tra không đọc được đúng phân bổ mong muốn của tháng 07 và ngày chuyển. Cần kiểm tra/lưu interval đến 31/07 cho CC-PACK và interval từ 01/08 cho CC-QA, cùng ngày hiệu lực và dấu vết thay đổi.

Không khẳng định mọi thay đổi đều không có bút toán. Nếu thay đặc tính liên quan profit center/segment trong mô hình đã cấu hình tương ứng, có thể có transfer posting; phải đọc kết quả thực tế.

Một hồ sơ kiểm chứng hoàn chỉnh cần trả lời riêng ba điều: tài sản thuộc nhóm nào, giá trị được tính thế nào và các nghiệp vụ đi vào tài khoản/đối tượng nào. Khi cả ba khớp nguồn và kỳ vọng, mới kết luận dữ liệu master cùng account determination đáp ứng phạm vi ca.
