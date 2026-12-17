# Thiết lập depreciation area và tham số khấu hao theo phạm vi kế toán áp dụng

## 1. Mục tiêu và phạm vi

Một tài sản có thể cần các giá trị khác nhau cho báo cáo theo nguyên tắc kế toán địa phương, báo cáo tập đoàn, mục đích thuế hoặc quản trị. Sự khác biệt có thể nằm ở khoản được vốn hóa, thời gian sử dụng, phương pháp khấu hao, thời điểm bắt đầu hoặc đồng tiền. Depreciation area giúp biểu diễn các góc nhìn đó trong FI-AA.

Thiết lập đúng không chỉ là tạo thêm một mã area. Người làm SAP_FUNCTIONAL phải chứng minh mỗi góc nhìn có mục đích rõ, tính đúng giá trị, cập nhật đúng nơi và có thể đối chiếu với sổ cái. Bài tập trung vào các quyết định cấu hình và cách kiểm chứng dữ liệu chủ, chứng từ, kế hoạch khấu hao và bút toán FI.

Sau bài học, người học cần:

- Lập được ma trận depreciation area — accounting principle — ledger group — currency — posting behavior.
- Phân biệt area thực, area dẫn xuất, area không post và area dùng cho đồng tiền song song.
- Tách quy tắc nhận APC khỏi quy tắc nhận depreciation terms.
- Đọc được tác động của depreciation key, useful life, scrap value, asset value date và period control.
- Kiểm chứng planned depreciation, posted depreciation, APC, accumulated depreciation và net book value.
- Phát hiện cộng trùng giữa các area, ánh xạ sai ledger hoặc dùng nhầm quy tắc của phiên bản khác.

Bài chọn mô hình SAP S/4HANA new Asset Accounting với **ledger approach** làm ca chính. Tên trường và khả năng cấu hình phải được đối chiếu trên sản phẩm, release và phạm vi triển khai thực tế. Accounts approach, chuyển đổi từ classic Asset Accounting và các chức năng mới theo release có thể có điều kiện riêng; không sao chép nguyên một thiết kế sang mọi hệ thống.

Các mã area, ledger, tài khoản và depreciation key trong ca học là giả định. Thời gian khấu hao 5 năm hay 4 năm không phải khẳng định bắt buộc của một chuẩn mực hoặc luật thuế. Việc xác định nguyên tắc kế toán và chính sách phải do bên có trách nhiệm chốt trước khi chuyển thành cấu hình.

## 2. Depreciation area nằm ở đâu trong mô hình FI-AA

### 2.1. Company code, chart of accounts và chart of depreciation

| Đối tượng | Vai trò |
|---|---|
| Company code | Đơn vị hạch toán, có thiết lập kế toán và phạm vi dữ liệu tài sản |
| Chart of accounts | Danh mục tài khoản G/L dùng cho hạch toán |
| Chart of depreciation | Tập hợp depreciation area và các quy tắc định giá/khấu hao liên quan |
| Depreciation area | Một cách quản lý hoặc biểu diễn giá trị của cùng tài sản |
| Asset class | Phân nhóm tài sản, cung cấp các điều khiển và giá trị mặc định |
| Asset master | Dữ liệu cụ thể của tài sản, gồm terms theo area và dữ liệu phân bổ |
| Accounting principle | Nguyên tắc định giá/kế toán mà một nhóm area đại diện |
| Ledger/ledger group | Nơi và phạm vi ghi nhận giá trị sổ cái theo thiết kế |

Một company code dùng một chart of depreciation; chart đó có thể được dùng chung khi các company code đáp ứng điều kiện tương thích. Chart of accounts và chart of depreciation là hai đối tượng khác nhau; SAP trình bày các quan hệ nền tảng trong [Checking Asset Accounting Configuration Data](https://learning.sap.com/courses/configuring-basic-settings-for-asset-accounting/checking-asset-accounting-configuration-data_ac2e5522-4176-4e52-9216-ea25f57caef9).

Không tạo một chart of accounts mới chỉ vì cần một góc nhìn khấu hao mới. Ngược lại, có nhiều area cũng không tự tạo đủ các tài khoản nguyên giá, khấu hao lũy kế và chi phí khấu hao.

### 2.2. Một tài sản, nhiều góc nhìn

Giả sử máy M-01 có giá trị mua 120 triệu. Theo chính sách A, thời gian khấu hao là 5 năm; theo chính sách B là 4 năm. Doanh nghiệp không mua hai máy. Đây là một tài sản vật lý với hai cách phân bổ chi phí.

Nếu area A có APC 120 và area B có APC 120, tổng đầu tư không phải 240. Hai con số thuộc hai phạm vi định giá. Khi báo cáo tài sản, phải chọn hoặc phân biệt rõ từng phạm vi thay vì cộng chúng.

Cũng không mặc định số dư giữa các area phải bằng nhau. APC có thể bằng nhưng khấu hao khác; APC cũng có thể khác nếu phạm vi vốn hóa theo hai nguyên tắc không giống nhau.

### 2.3. Mã area không tự mang ý nghĩa cố định

Area 01 thường xuất hiện trong ví dụ, nhưng không thể chỉ nhìn mã 01 rồi kết luận đó luôn là local GAAP hoặc luôn thuộc leading ledger 0L. SAP S/4HANA cho phép ánh xạ linh hoạt và nêu rõ 01 không bắt buộc gắn với 0L; xem [Defining How Depreciation Areas Post to the General Ledger](https://learning.sap.com/courses/configuring-asset-accounting-in-sap-s4hana/defining-how-depreciation-areas-post-to-the-general-ledger).

Tên mô tả “Book”, “Tax” hay “Group” cũng chưa đủ. Phải xem accounting principle, ledger group, currency, loại area, posting behavior và quy tắc nhận giá trị.

## 3. Phân loại area và cách sử dụng

### 3.1. Real area và derived area

**Real depreciation area** quản lý giá trị phục vụ định giá theo thiết kế của area. Nó có thể nhận giá trị giao dịch và tính toán theo các tham số liên quan. “Real” không tự đồng nghĩa chắc chắn post G/L.

**Derived depreciation area** được tính theo công thức từ các real area. Ví dụ lấy góc nhìn B trừ góc nhìn A để theo dõi chênh lệch. SAP mô tả khả năng dùng quan hệ cộng/trừ và area chỉ phục vụ reporting trong [Derived Depreciation Areas](https://help.sap.com/docs/SAP_ERP/b350210eef6443b6bb3a155840ff905c/ea5e9351044fe44fe10000000a44176d.html).

Derived area không phải một tài sản mới hay một khoản mua bổ sung. Không nhập giá mua vào đó thêm một lần chỉ vì báo cáo đang có giá trị 0.

Loại derived và việc post phải được xem riêng. Không suy quy tắc “mọi derived area đều không post” cho tất cả kịch bản; một số chức năng đặc thù có thiết kế riêng. Trong ca chính, derived area được chọn rõ là chỉ reporting và không post.

### 3.2. Posting area và non-posting area

| Thiết kế | Ý nghĩa cần kiểm chứng |
|---|---|
| Area cập nhật giá trị tài sản và post khấu hao định kỳ | Có đích G/L, tài khoản và quy trình post tương ứng |
| Area chỉ post một số loại giá trị theo phạm vi hỗ trợ | Phải đọc chính xác loại giá trị được post |
| Area không post G/L | Có thể vẫn quản lý/tính/hiển thị giá trị cho mục đích thiết kế |
| Area phụ cho đồng tiền song song | Không tự là một nguyên tắc kế toán mới hoặc một bộ giao dịch mua mới |
| Derived area chỉ reporting | Cho biết chênh lệch theo công thức, không tạo thêm bộ giá trị độc lập trong G/L |

Không hiểu “real-time” của một posting option là ordinary depreciation được tự post ngay mỗi ngày. Trong mô hình SAP đang xét, khấu hao được post theo xử lý định kỳ; cần phân biệt thời điểm cập nhật APC với thời điểm post depreciation. Các lựa chọn posting và khác biệt này được mô tả tại [Defining How Depreciation Areas Post to the General Ledger](https://learning.sap.com/courses/configuring-asset-accounting-in-sap-s4hana/defining-how-depreciation-areas-post-to-the-general-ledger).

Khi đọc chỉ báo số của posting option, luôn đọc kèm nhãn và phiên bản. Không mang nguyên bảng indicator của classic Asset Accounting vào thiết kế S/4HANA mới mà chưa kiểm tra.

### 3.3. Area phục vụ đồng tiền khác

Một area USD có thể là cùng valuation với area VND nhưng biểu diễn giá trị bằng đồng tiền khác theo thiết kế. Nó không tự có thời gian khấu hao hoặc chính sách ghi nhận độc lập.

Cần xác định currency type, currency key, nguồn chuyển đổi và quan hệ với đồng tiền ledger. Không gộp việc “cần báo cáo quy đổi USD” với việc “cần một valuation khác”. Báo cáo quy đổi và area quản lý giá trị lịch sử bằng ngoại tệ có thể cho kết quả khác nhau.

Không suy rằng area có nhãn “does not post” nghĩa là giá trị đồng tiền đó không thể có trong journal của valuation. Phải xem vai trò của area phụ và cách ledger nhận các currency amount của nghiệp vụ.

## 4. Thiết kế accounting principle và ledger

### 4.1. Ledger approach và accounts approach

| Cách tiếp cận | Cách phân biệt giá trị trong G/L |
|---|---|
| Ledger approach | Các valuation được quản lý trên ledger phù hợp |
| Accounts approach | Các valuation có thể được phân biệt bằng bộ tài khoản theo thiết kế |
| Chỉ reporting | Giá trị không nhất thiết có bộ bút toán G/L riêng |

SAP trình bày hai cách tiếp cận và các điều kiện tương ứng trong [Parallel Accounting in Asset Accounting](https://learning.sap.com/courses/configuring-asset-accounting-in-sap-s4hana/parallel-accounting-in-asset-accounting).

Bài dùng ledger approach. Không trộn cấu hình bộ tài khoản delta của một kịch bản accounts approach vào ca này chỉ vì cùng có hai area.

### 4.2. Lập chuỗi ánh xạ

~~~text
Chính sách định giá
       |
       v
Accounting principle
       |
       v
Ledger group và ledger phù hợp
       ^
       |
Depreciation area + currency + posting behavior
       ^
       |
Asset class defaults ---> Asset master terms
       |
       v
Giá trị FI-AA ---> Bút toán G/L trong đúng phạm vi
~~~

Từng mũi liên hệ phải có dữ liệu hoặc thiết lập cụ thể. Tạo area có tên “Group” mà chưa có đích ledger không giải quyết yêu cầu báo cáo tập đoàn.

Trong new Asset Accounting, các area đại diện cùng valuation cần được gắn nguyên tắc nhất quán; cả non-posting area và delta reporting area cũng cần được kiểm tra assignment theo mô hình của phiên bản. Không để trống rồi cho rằng vì không post nên không liên quan kế toán.

### 4.3. Ma trận yêu cầu trước khi tạo area

| Câu hỏi | Ví dụ câu trả lời đủ rõ |
|---|---|
| Phạm vi định giá nào? | Chính sách nội bộ đã duyệt LOCAL và GROUP |
| Có khác quy tắc vốn hóa không? | Ca chính: chưa khác, APC cùng 120 |
| Có khác khấu hao không? | LOCAL 5 năm, GROUP 4 năm |
| G/L cần ghi nhận không? | Hai valuation đều cần post |
| Dùng ledger hay tài khoản? | Ledger approach |
| Đồng tiền nào? | Ca chính chỉ VND để dễ kiểm tra |
| Area nào chỉ giải thích chênh lệch? | Area derived 60 = 30 - 01, reporting |
| Những loại nghiệp vụ nào cần thử? | Acquisition, khấu hao, thay đổi terms; mở rộng thêm retirement khi triển khai |

Nếu chưa chốt phạm vi này, tạo nhiều area dự phòng thường làm tăng quan hệ phải bảo trì mà không làm rõ được mục đích.

## 5. Hai luồng nhận dữ liệu: APC và depreciation terms

### 5.1. APC không phải tham số khấu hao

APC là acquisition and production costs được quản lý theo quy tắc vốn hóa. Depreciation terms là các tham số như key, useful life và các điều khiển tính khấu hao.

Hai area cùng APC 120 vẫn có thể có useful life khác nhau. Nhận cùng APC không phải lý do bắt buộc sao chép toàn bộ depreciation terms giữa hai nguyên tắc.

| Luồng | Câu hỏi |
|---|---|
| Transfer/adoption of APC values | Area nhận giá trị giao dịch từ đâu, có bắt buộc giống nguồn không? |
| Transfer/adoption of depreciation terms | Area nhận key, life hoặc terms từ đâu, có cho khác không? |
| Derived formula | Area tính từ quan hệ giữa các giá trị đã xác định như thế nào? |

Không dùng transfer of terms để thay cho công thức derived. Một area dẫn xuất chênh lệch cũng không phải area nhận lại nguyên giá như một acquisition mới.

### 5.2. Giá trị bằng nhau không có nghĩa được nhận chéo tùy ý

Trong new Asset Accounting, area đại diện chính cho một valuation có điều kiện riêng về không nhận APC từ area khác; các area phụ theo valuation phải tuân theo quan hệ nhận giá trị hợp lệ. Quy tắc này cần được xác nhận khi thiết kế parallel accounting; xem [Parallel Accounting in Asset Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/67e323b7117e4c91869c258933f47182/11a9445269598544e10000000a44538d.html).

Trong ca chính, 01 và 30 là hai real area chính của hai valuation. Cả hai có thể nhận 120 từ cùng nghiệp vụ acquisition hợp lệ mà không cần cấu hình area 30 “adopt identical APC from 01” xuyên qua hai valuation.

Phải kiểm tra cả nguồn và ràng buộc identical. Một tham số bị khóa không hẳn do thiếu quyền; có thể do area được thiết kế nhận terms giống nguồn hoặc maintenance level không cho sửa tại asset.

### 5.3. Không đoán tác động của giao dịch chỉ từ ô chọn area

Một giao dịch giới hạn ở một area có thể còn cập nhật các area phụ nhận giá trị theo transfer logic. Ngược lại, retirement hoặc transfer có logic phân bổ riêng; không áp dụng máy móc cách cập nhật acquisition cho mọi loại nghiệp vụ. SAP mô tả phạm vi cập nhật trong [Updating Values in the Depreciation Area](https://help.sap.com/docs/SAP_ERP/b350210eef6443b6bb3a155840ff905c/7e854b513404640be10000000a44176d.html).

Khi kiểm chứng, liệt kê area bị tác động thực sự sau post. Không chỉ chụp màn hình nhập có chọn 01 rồi kết luận chỉ 01 thay đổi.

## 6. Các tham số khấu hao cần hiểu

### 6.1. Depreciation key

Depreciation key chứa các điều khiển tính khấu hao. Những thành phần có thể liên quan gồm base method, declining-balance, multilevel, maximum amount, period control và changeover tùy key.

Không chọn key chỉ từ tên có chữ “straight line”. Hai key đều có vẻ đường thẳng nhưng khác base value, quy tắc nửa năm, tháng bắt đầu, giá trị còn lại hoặc chuyển phương pháp có thể cho kết quả khác.

Cấu trúc key và vai trò các phương pháp được SAP giải thích tại [Depreciation Key](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/a19cc2531bb9b44ce10000000a174cb4.html). Trong Public Edition, các key dựng sẵn và khả năng tạo/sửa có phạm vi riêng; không mặc định có thể chỉnh như hệ thống on-premise.

### 6.2. Useful life, scrap value và base value

| Tham số | Điều cần đọc |
|---|---|
| Useful life | Tổng thời gian hay thời gian còn lại theo phương pháp; đơn vị năm/kỳ |
| Expired useful life | Phần thời gian đã qua của tài sản, đặc biệt khi chuyển dữ liệu |
| Scrap/residual value | Giá trị không khấu hao hoặc cách ảnh hưởng base theo key |
| Base value | APC, NBV hoặc cơ sở khác theo method |
| Depreciation phase/changeover | Khi nào đổi phương pháp hoặc tỷ lệ |

Không nhập “60” vào trường năm vì chính sách là 60 tháng. Cũng không tự tính APC chia useful life nếu key dùng NBV còn lại, số dư giảm dần hoặc sản lượng.

### 6.3. Asset value date và period control

Ngày chứng từ, ngày hạch toán, capitalization date, asset value date và depreciation start date là các thông tin khác nhau. Chúng có liên quan nhưng không được thay tên cho nhau.

Trong các quy trình được xét, asset value date kết hợp period control giúp xác định thời điểm bắt đầu khấu hao theo area. Có thể là đầu tháng giao dịch, tháng sau, quy tắc nửa năm hoặc cách khác tùy key; xem [Processing Acquisitions](https://learning.sap.com/courses/configuring-asset-accounting-in-sap-s4hana/processing-acquisitions).

Không sửa ngày hạch toán chỉ để ép khấu hao bắt đầu sớm hơn khi vấn đề thật nằm ở asset value date hoặc period control. Trước hết cần xác định dữ kiện nghiệp vụ và quy tắc đã phê duyệt.

### 6.4. Fiscal year, period và dữ liệu phân bổ

Ca học dùng năm lịch và 12 kỳ tháng đều để tính minh họa. Hệ thống thực có thể có fiscal year variant, kỳ rút ngắn hoặc lịch khác; phải quy đổi đúng số kỳ.

Cost center hoặc đối tượng nhận chi phí không phải useful life. Một area tính đúng khấu hao nhưng post thất bại vì cost center không hợp lệ vẫn là ca chưa hoàn thành. Cần kiểm tra cả terms lẫn account assignment.

## 7. Trình tự thiết lập theo phạm vi kế toán

### 7.1. Bước 1 — Chốt ma trận valuation trước cấu hình

Ghi rõ accounting principle nào cần theo dõi, phạm vi vốn hóa, phương pháp khấu hao, useful life, giá trị còn lại, đồng tiền và nhu cầu post. Mỗi yêu cầu phải có người xác nhận nghiệp vụ.

Một ma trận chưa đủ nếu chỉ ghi “local, tax, group” mà chưa biết góc nhìn nào thực sự cần journal. Không biến area reporting thành posting area chỉ để thấy thêm một chứng từ.

### 7.2. Bước 2 — Kiểm tra FI-GL

Xác nhận ledger, ledger group, accounting principle, đồng tiền và năm tài chính liên quan. Với ledger approach, đích valuation phải nhất quán, không tạo chồng lấn ngoài thiết kế khiến một ledger nhận hai bộ giá trị đầy đủ cho cùng phạm vi.

Đồng tiền song song của FI-AA cần phù hợp với FI-GL. Khi dùng chung chart of depreciation cho nhiều company code, kiểm tra điều kiện về ledgers/currencies trước khi quyết định dùng chung.

Bài không dùng thêm currency area để đơn giản số học. Triển khai có group currency phải mở rộng ma trận thay vì cho rằng VND trong hai area đã tự giải quyết mọi currency type.

### 7.3. Bước 3 — Định nghĩa area và giá trị được quản lý

Với mỗi area, ghi lại:

| Thuộc tính | Câu hỏi xác minh |
|---|---|
| Real/derived | Giá trị độc lập hay công thức từ area khác? |
| Purpose/accounting principle | Đại diện valuation nào? |
| Posting behavior | APC, depreciation và loại giá trị nào cập nhật G/L? |
| Currency | Đúng currency type và đồng tiền chưa? |
| Managed values | Có quản lý APC, ordinary depreciation và các loại cần dùng không? |
| Sign/value rules | Có cho APC/NBV dương hoặc âm theo nghiệp vụ không? |
| Formula nếu derived | Đúng nguồn, hệ số, chiều và mục đích reporting không? |
| Assignment | Có phù hợp ledger group và company code không? |

Không bật cho phép NBV âm ở mọi area để vượt một lỗi. Với tài sản khấu hao thông thường của ca, NBV không được đi dưới 0. Với derived difference, giá trị âm có thể chỉ biểu diễn chênh lệch hợp lệ giữa hai valuation.

SAP lưu ý quy tắc NBV của derived area có thể ảnh hưởng phép tính của các real area trong một số thiết kế. Do đó phải kiểm tra thuộc tính reporting và value rules khi thiết lập, không chỉ công thức; xem [Derived Depreciation Areas](https://help.sap.com/docs/SAP_ERP/b350210eef6443b6bb3a155840ff905c/ea5e9351044fe44fe10000000a44176d.html).

### 7.4. Bước 4 — Thiết lập transfer logic

Kiểm tra riêng bảng nhận APC và bảng nhận depreciation terms. Đánh dấu area nào là nguồn, area nào phụ thuộc và trường nào buộc identical.

Trong ca chính, area 01 và 30 là valuation chính độc lập; không buộc terms 30 giống 01 vì life khác nhau. Area 60 dùng công thức nên không được thiết kế như một acquisition thứ ba.

Sau đó kiểm tra liệu một thay đổi tại nguồn có tác động tới area phụ ngoài ý định không. Tránh quan hệ vòng hoặc nhận chéo không hợp lệ; dùng kiểm tra nhất quán của phiên bản thay vì chỉ quan sát một dòng cấu hình.

### 7.5. Bước 5 — Asset class và master data

Asset class cần có area được kích hoạt/áp dụng phù hợp và defaults của terms. Screen layout/maintenance level quyết định dữ liệu được bảo trì ở cấp class, main asset hay subnumber.

SAP mô tả các cấp bảo trì và account determination key trong [Explaining the Components of an Asset Class](https://learning.sap.com/courses/configuring-asset-accounting-in-sap-s4hana/explaining-the-components-of-an-asset-class).

Khi tạo tài sản kiểm thử, đọc lại từng area trên master. Không dừng ở việc bảng default đã có useful life đúng; một asset hiện có có thể đang giữ tham số khác cần được giải thích. Không giả định sửa class sẽ tự sửa toàn bộ tài sản lịch sử.

### 7.6. Bước 6 — Tài khoản và account assignment

Kiểm tra tài khoản APC, accumulated depreciation, depreciation expense và các tài khoản cần cho loại giao dịch được kiểm chứng. Account determination phải phù hợp asset class, area và chart of accounts theo thiết kế.

Nếu hai valuation ghi vào hai ledger, chúng có thể dùng cùng số tài khoản với giá trị khác nhau theo ledger. Không bắt buộc tạo hai bộ tài khoản chỉ vì có hai area; đó là lựa chọn kiến trúc cần nhất quán với cách tiếp cận đã chọn.

Kiểm tra cost center hoặc đối tượng nhận chi phí có hiệu lực trong kỳ cần post. Nếu thiếu, sửa nguồn phân bổ phù hợp; không chọn một cost center bất kỳ chỉ để test run hết lỗi.

### 7.7. Bước 7 — Lịch và quy trình post khấu hao

Xác nhận tần suất post, các kỳ được phép, document type và các điều khiển liên quan của company code/area. Không hiểu kế hoạch 12 tháng là 12 kỳ đã có journal.

Cần có cách đọc log và chứng từ sau chạy thử, chạy thực, hoặc tính lại theo chức năng của sản phẩm. Bài chỉ yêu cầu hiểu quan hệ giữa kế hoạch và posting; không thay hướng dẫn vận hành đóng kỳ đầy đủ.

### 7.8. Bước 8 — Chứng minh trên tài sản mẫu

Tài sản mẫu phải đủ đơn giản để tính tay và đủ khác biệt để phát hiện lỗi. Nếu mọi area dùng cùng life và cùng giá trị, ánh xạ sai đôi khi vẫn khó nhận ra.

Ca dưới đây cố ý dùng life khác nhau để phân biệt ledger. Sau đó mới mở rộng sang ngày mua giữa năm, khác phạm vi vốn hóa, thay đổi terms và giao dịch giảm tài sản.

## 8. Ca xuyên suốt: một máy, hai valuation và một area chênh lệch

### 8.1. Dữ kiện và giả định

Công ty C410 mua máy AS-410-01 với APC 120.000.000 VND. Tài sản được đưa vào sử dụng theo dữ kiện ca vào 01/01/N. Hai chính sách giả định đã được phê duyệt:

- LOCAL: phân bổ đường thẳng trong 5 năm.
- GROUP: phân bổ đường thẳng trong 4 năm.
- Cả hai không có scrap value và bắt đầu khấu hao từ 01/01/N.
- Năm tài chính là năm lịch, 12 kỳ tháng.
- Không có acquisition bổ sung, retirement, transfer, revaluation, special/unplanned depreciation, thuế hoặc tỷ giá trong ca.
- Mỗi năm đủ 12 tháng; không dùng day-exact, half-year hoặc quy tắc đặc biệt khác.
- Tài sản thuộc asset class MACH, cost center CC410 hợp lệ.

ZSL1 là ký hiệu depreciation key giả định với hành vi đường thẳng từ APC theo useful life và lịch tháng nêu trên. Không mặc định hệ thống có sẵn mã ZSL1 hoặc một mã chuẩn nào khác cho đúng hành vi này.

### 8.2. Ma trận area của ca

| Area | Loại và mục đích | Accounting principle | Đích G/L | Đồng tiền | Terms/công thức |
|---|---|---|---|---|---|
| 01 | Real, valuation LOCAL | AP_LOCAL | Ledger group LG_LOCAL, ledger 0L trong ca | VND | ZSL1, 5 năm |
| 30 | Real, valuation GROUP | AP_GROUP | Ledger group LG_GROUP, ledger 2L trong ca | VND | ZSL1, 4 năm |
| 60 | Derived, chỉ reporting chênh lệch | AP_GROUP theo thiết kế ca | Không post G/L | VND | 30 - 01 |

AP_LOCAL, AP_GROUP, LG_LOCAL và LG_GROUP là mã minh họa. Mối liên hệ 01→0L trong bảng là lựa chọn của ca, không phải ý nghĩa cố định của mã area.

Area 01 và 30 nhận APC từ nghiệp vụ acquisition theo phạm vi tương ứng; chúng không lấy terms identical của nhau. Area 60 chỉ tính chênh lệch, không có một lần mua và một lịch useful life riêng.

Trước triển khai thực tế, kiểm tra việc định nghĩa derived area, assignment, formula và reporting behavior được phiên bản hỗ trợ như thiết kế. Không lấy bảng học tập làm transport cấu hình hoàn chỉnh.

### 8.3. Kiểm chứng acquisition

Sau khi post acquisition hợp lệ:

| Chỉ tiêu | Area 01 | Area 30 | Area 60 = 30 - 01 |
|---|---:|---:|---:|
| APC, triệu VND | 120 | 120 | 0 |
| Khấu hao lũy kế lúc đầu | 0 | 0 | 0 |
| NBV lúc đầu | 120 | 120 | 0 |

Area 60 bằng 0 là đúng vì hai valuation đang có cùng APC và chưa khấu hao. Không post thêm 120 vào area 60 để “làm đủ giá trị”.

G/L của hai ledger cần nhận đúng giá trị theo thiết kế acquisition. Có thể có các chứng từ valuation-specific và technical clearing khi tích hợp AP; không mô phỏng việc này bằng cách tạo hai vendor invoice 120. Chỉ có một giao dịch mua 120 trong dữ kiện.

Tổng APC của doanh nghiệp theo LOCAL là 120, theo GROUP cũng là 120. Không lập báo cáo “tổng nguyên giá 240” bằng cách cộng hai area.

### 8.4. Tính khấu hao kế hoạch

Area 01:

~~~text
Useful life = 5 năm = 60 tháng
Khấu hao năm đủ = 120 / 5 = 24 triệu
Khấu hao tháng = 120 / 60 = 2 triệu
~~~

Area 30:

~~~text
Useful life = 4 năm = 48 tháng
Khấu hao năm đủ = 120 / 4 = 30 triệu
Khấu hao tháng = 120 / 48 = 2,5 triệu
~~~

Đây là công thức đúng với những giả định cụ thể của ca. Nếu đổi base, period control, scrap value hoặc method, phải tính lại kỳ vọng; không dùng hai phép chia này như công thức tổng quát cho mọi key.

### 8.5. Kế hoạch theo kỳ và theo năm

| Thời điểm | Khấu hao lũy kế 01 | NBV 01 | Khấu hao lũy kế 30 | NBV 30 |
|---|---:|---:|---:|---:|
| Ban đầu | 0 | 120 | 0 | 120 |
| Sau tháng 1 | 2 | 118 | 2,5 | 117,5 |
| Sau tháng 3 | 6 | 114 | 7,5 | 112,5 |
| Sau tháng 6 | 12 | 108 | 15 | 105 |
| Cuối năm N | 24 | 96 | 30 | 90 |

Đơn vị là triệu VND; khấu hao lũy kế trong bảng được trình bày bằng số dương thể hiện mức đã phân bổ. Đây là mức dự kiến nếu toàn bộ các kỳ nêu trên đã được post đầy đủ, không phải bằng chứng các posting đã tồn tại.

Nếu đang xem planned year N trước kỳ cuối, có thể thấy kế hoạch cả năm 24 hoặc 30 trong khi posted depreciation lũy kế chỉ mới tới tháng đã chạy. Hai con số có mục đích khác nhau.

### 8.6. Post khấu hao tháng đầu vào đúng ledger

Logic bút toán tháng 1 của ca:

| Ledger | Nợ | Có | Số tiền, triệu VND |
|---|---|---|---:|
| 0L | Chi phí khấu hao DEP_EXP | Khấu hao lũy kế ACC_DEP | 2 |
| 2L | Chi phí khấu hao DEP_EXP | Khấu hao lũy kế ACC_DEP | 2,5 |

Không phải một bộ sổ duy nhất có chi phí 4,5. Ledger 0L của ca ghi 2; ledger 2L ghi 2,5 theo valuation tương ứng.

Area 60 không tạo thêm Nợ chi phí 0,5/Có khấu hao lũy kế 0,5 trong ca. Nếu tạo thêm bút toán chênh lệch đó vào ledger đã có đủ 2,5, có nguy cơ làm ledger GROUP nhận thừa chi phí.

Kiểm chứng phải có số document, ledger/group, kỳ, tài khoản, amount và account assignment. Không suy từ việc area 30 planned 2,5 rằng G/L 2L chắc chắn đã có 2,5.

### 8.7. Đọc area 60 và dấu chênh lệch

Cuối năm N:

~~~text
Chênh lệch APC = 120 - 120 = 0
Chênh lệch mức khấu hao lũy kế, trình bày dương = 30 - 24 = +6
Chênh lệch NBV = 90 - 96 = -6
~~~

Nếu trường khấu hao được hiển thị có dấu giảm tài sản, area 01 có -24 và area 30 có -30; công thức 30 - 01 cho khấu hao là -30 - (-24) = -6. Dấu của cột “mức khấu hao” dương ở bảng học tập không được nhầm với dấu stored/display value của mọi báo cáo SAP.

NBV -6 ở derived area reporting có nghĩa GROUP thấp hơn LOCAL 6 triệu. Nó không nói tài sản vật lý bị âm 6 triệu hoặc còn phải khấu hao thêm 6 vào cả hai ledger.

Nếu đảo công thức thành 01 - 30 thì NBV chênh lệch là +6. Cả hai chiều có thể phục vụ mục đích khác nhau, nhưng tên báo cáo, công thức và cách giải thích phải thống nhất.

### 8.8. Kiểm tra đủ vòng đời theo kế hoạch của ca

| Cuối năm | NBV LOCAL/01 | NBV GROUP/30 |
|---|---:|---:|
| N | 96 | 90 |
| N+1 | 72 | 60 |
| N+2 | 48 | 30 |
| N+3 | 24 | 0 |
| N+4 | 0 | 0 |

Với đúng giả định không có phát sinh bổ sung và không cho khấu hao dưới 0, GROUP kết thúc trước LOCAL một năm. Không kéo GROUP xuống âm 30 ở năm N+4 chỉ vì LOCAL vẫn đang khấu hao.

Tại N+4, chênh lệch NBV lại bằng 0. Điều đó không làm các khoản khác biệt chi phí từng năm trước biến mất khỏi lịch sử. Báo cáo chênh lệch cần thể hiện cả số đầu kỳ, biến động và số cuối kỳ khi phân tích nhiều năm.

## 9. Phân biệt kế hoạch, tính lại và post

### 9.1. Kế hoạch khấu hao chưa phải journal

| Dữ liệu | Ý nghĩa |
|---|---|
| Planned depreciation | Mức được tính theo terms và dữ liệu giao dịch hiện tại |
| Posted depreciation | Mức đã được ghi nhận qua xử lý posting có hiệu lực |
| Planned NBV | Giá trị dự kiến sau những khoản kế hoạch được xét |
| Book/posted value tại key date | Giá trị theo các nghiệp vụ đã ghi tại thời điểm đối chiếu |
| Simulation | Kỳ vọng theo giả định mô phỏng, chưa tự là chứng từ |

Nếu Asset Explorer hoặc ứng dụng tài sản hiển thị kế hoạch cả năm 30 mà G/L mới có 15 sau 6 tháng, đó có thể là chênh lệch thời gian hoàn toàn hợp lý. Trước kết luận sai, thống nhất cùng kỳ, cùng loại giá trị và cùng valuation.

### 9.2. Thay terms và thay Customizing không giống nhau

Đổi key hoặc useful life trên asset master, đổi default ở asset class và sửa định nghĩa key là ba thao tác khác nhau về phạm vi tác động.

Một key đang được dùng bởi nhiều tài sản không nên bị sửa chỉ để giải quyết một asset có ngoại lệ. Trong Public Edition, khả năng sửa key dựng sẵn còn có giới hạn. Với môi trường cho phép thay đổi, phải đánh giá các asset và năm đang mở có thể bị ảnh hưởng.

SAP nêu việc thay Customizing của depreciation key không tự sửa số khấu hao trên các asset đã active; cần thực hiện recalculation phù hợp, khác với việc thay terms trên asset và để hệ thống tính lại theo quy trình; xem [Defining Depreciation Areas, Keys, Calculation, and Posting](https://learning.sap.com/courses/configuring-asset-accounting-in-sap-s4hana/defining-depreciation-areas-keys-calculation-and-posting).

Recalculation xác định lại kế hoạch. Nó không tự chứng minh các số chênh lệch đã được post vào đúng ledger.

### 9.3. Thay đổi có hiệu lực theo thời gian

Khi policy thay useful life, ghi rõ ngày hiệu lực, tổng life mới hay remaining life mới, cách xử lý NBV còn lại và phạm vi năm được điều chỉnh.

Thay đổi không quản lý theo thời gian có thể ảnh hưởng các năm còn mở. SAP trình bày tác động tới open fiscal years và khả năng dùng interval theo thời gian trong [Preparing a Depreciation Run](https://learning.sap.com/courses/asset-accounting-processes/preparing-a-depreciation-run_a7989bf3-5294-457b-a15e-92bc051542c0).

Không mặc định mọi lần đổi life đều hồi tố, cũng không mặc định mọi lần đổi đều chỉ tác động tương lai. Phải dùng đúng chức năng, interval và quy tắc đã được duyệt.

### 9.4. Ví dụ điều chỉnh ước tính riêng

Nhánh này độc lập với ca chính về phương pháp tính sau thay đổi. Giả sử area LOCAL có APC 120, đã khấu hao 2 năm với tổng 48, NBV còn 72. Chính sách được duyệt yêu cầu từ đầu năm thứ ba phân bổ **NBV 72 còn lại trong 4 năm**, không tính lại hai năm trước.

Kỳ vọng số học:

~~~text
Khấu hao mỗi năm mới = 72 / 4 = 18
Khấu hao mỗi tháng mới = 18 / 12 = 1,5
NBV sau năm thứ ba = 72 - 18 = 54
~~~

Không lấy 120 / 6 = 20 rồi coi đó là kết quả theo yêu cầu trên. Phương pháp/terms được cấu hình phải thực hiện đúng “NBV còn lại trong 4 năm”. Đây không phải khẳng định chỉ sửa trường useful life của key ZSL1 trong ca chính sẽ tự cho 18.

Nếu GROUP không thay đổi chính sách, không đồng thời đổi life của area 30. Kiểm tra transfer of terms để bảo đảm thay một area không vô tình sửa area khác.

## 10. Các biến thể cần kiểm tra trước khi áp dụng rộng

Các nhánh dưới đây độc lập với ca chính và với nhau. Không cộng dồn giá trị giữa các nhánh.

### 10.1. Tài sản mua giữa năm

Giả sử APC 120, useful life 5 năm, đường thẳng, mức tháng đủ là 2 triệu. Asset value date là 15/07/N.

| Quy tắc được giả định | Các tháng tính trong năm N | Khấu hao năm đầu |
|---|---|---:|
| Tính từ đầu tháng acquisition | Tháng 7 đến 12: 6 tháng | 12 |
| Tính từ tháng sau acquisition | Tháng 8 đến 12: 5 tháng | 10 |

Hai kết quả chỉ phản ánh hai giả định period control khác nhau. Không nhìn khấu hao 10 rồi kết luận useful life sai khi hệ thống đang dùng đúng quy tắc tháng sau.

Đối với key tính theo ngày, nửa năm hoặc quy tắc riêng khác, bảng tháng này không còn đủ. Trước thử, chốt rõ ngày bắt đầu kỳ vọng và tính theo đúng lịch; không chia số ngày một cách tùy tiện.

### 10.2. Khác phạm vi vốn hóa

Một ca khác có APC LOCAL 120 và GROUP 132 vì một khoản 12 chỉ được vốn hóa ở GROUP theo chính sách giả định đã được duyệt. LOCAL life 5 năm, GROUP life 4 năm, đều khấu hao đủ năm và không có scrap value.

| Chỉ tiêu cuối năm | LOCAL | GROUP | GROUP - LOCAL |
|---|---:|---:|---:|
| APC | 120 | 132 | 12 |
| Mức khấu hao lũy kế dương | 24 | 33 | 9 |
| NBV | 96 | 99 | 3 |

Cầu nối NBV:

~~~text
Chênh lệch NBV = Chênh lệch APC - Chênh lệch khấu hao lũy kế
              = 12 - 9 = 3
~~~

GROUP có khấu hao lớn hơn nhưng NBV vẫn lớn hơn vì APC cũng cao hơn. Không chỉ so depreciation rồi kết luận NBV phải thấp hơn.

Để thực hiện trên SAP, dùng nghiệp vụ valuation-specific phù hợp và chứng từ có dấu vết. Không mặc định có thể gõ hai APC khác nhau trong cùng một màn hình acquisition; quy tắc cập nhật và nhu cầu chứng từ riêng phải được xác nhận theo chức năng của phiên bản.

### 10.3. Đồng tiền song song

Giả sử riêng để tính minh họa, 120.000.000 VND tương ứng 4.800 USD theo tỷ giá giả định cố định 25.000 VND/USD tại nguồn. Một valuation 5 năm có khấu hao năm 24 triệu VND và giá trị tương ứng 960 USD theo chính giả định này.

Không cộng 120 triệu với 4.800 thành tổng nguyên giá. Không đổi useful life của area USD chỉ để giá trị USD bằng một báo cáo quy đổi theo tỷ giá khác tại ngày xem.

Khi chênh lệch xuất hiện, kiểm tra nguồn và ngày tỷ giá, currency type, valuation, phương pháp quản lý lịch sử hoặc quy đổi báo cáo. Các con số tỷ giá ở đây chỉ phục vụ số học; không phải tỷ giá thị trường hoặc hướng dẫn định giá ngoại tệ thực tế.

Một area khác currency nhưng cùng valuation thường cần terms nhất quán theo thiết kế. Nó không phải lý do tự tạo thêm một accounting principle mới.

### 10.4. Tài sản đang xây dựng và tài sản đã sẵn sàng sử dụng

Không áp dụng máy móc useful life của máy đã vận hành cho asset under construction. Cần kiểm tra asset class, trạng thái, loại nghiệp vụ và thời điểm chuyển sang tài sản hoàn thành theo chính sách.

Area phục vụ reporting, thuế hoặc chức năng đặc thù có thể có yêu cầu riêng. Vì vậy câu “mọi area của AuC đều không thể có bất kỳ loại khấu hao nào” là quá rộng. Trong một ca thiết bị thông thường, phải chứng minh thời điểm bắt đầu ordinary depreciation của tài sản hoàn thành đúng dữ kiện.

### 10.5. Tài sản chuyển dữ liệu cũ

Với tài sản đã sử dụng trước ngày chuyển hệ thống, không chỉ nhập APC và life như một tài sản mới. Cần đối chiếu capitalization/start date, expired life, accumulated depreciation và các giá trị kế thừa theo từng valuation.

Ví dụ tại đầu năm thứ ba, tài sản APC 120 của hai valuation trong ca chính có thể có:

| Dữ liệu đầu kỳ chuyển | LOCAL/01 | GROUP/30 |
|---|---:|---:|
| APC | 120 | 120 |
| Khấu hao lũy kế đã có | 48 | 60 |
| NBV | 72 | 60 |
| Số năm đã sử dụng | 2 | 2 |
| Thời gian còn lại theo kế hoạch gốc | 3 năm | 2 năm |

Không nhập lũy kế 48 cho cả hai chỉ vì cùng một tài sản. Cũng không nhập lại APC như mua mới rồi để hệ thống tính lại toàn bộ lịch sử không theo quy trình chuyển dữ liệu.

SAP mô tả vai trò capitalization date, expired useful life và dữ liệu chuyển trong [Manual Legacy Data Transfer](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/aeff248b537848bc838f5a4c17c0cbc5.html?q=scrap).

Đọc số dư đầu kỳ và phần cần post trong SAP tách biệt. Giá trị đã khấu hao ở hệ thống cũ không được tính như một khoản chi phí mới chỉ vì nó vừa được đưa vào hệ thống.

## 11. Đối chiếu FI-AA với G/L

### 11.1. Cầu nối giá trị theo một area

Với ca đơn giản:

~~~text
APC cuối = APC đầu + Tăng vốn hóa - Giảm nguyên giá ± Điều chỉnh hợp lệ

Khấu hao lũy kế cuối, biểu diễn mức giảm bằng số dương
= Lũy kế đầu
+ Khấu hao đã post
- Khấu hao lũy kế được loại khi giảm tài sản
± Điều chỉnh hợp lệ

NBV = APC - Khấu hao lũy kế
~~~

Khi có unplanned depreciation, revaluation, special depreciation hoặc các thành phần khác, mở rộng cầu nối theo từng loại giá trị. Không đưa một con số vào cột “khác” mà thiếu chứng từ giải thích.

Phân biệt chi phí khấu hao của kỳ với khấu hao lũy kế từ nhiều năm. Số 24 trong chi phí năm N không luôn bằng tổng credit balance accumulated depreciation nếu tài sản đã có các năm trước.

### 11.2. Phạm vi cần khóa trước so sánh

| Chiều đối chiếu | Phải thống nhất |
|---|---|
| Company code | Cùng đơn vị hạch toán |
| Asset và subnumber | Bao gồm đủ hoặc loại đúng phạm vi |
| Depreciation area/accounting principle | Đúng valuation cần so |
| Ledger/ledger group | Đúng đích tương ứng của valuation |
| Đồng tiền/currency type | Không lẫn giá trị VND với USD hoặc đồng tiền khác |
| Năm/kỳ/key date | Cùng thời điểm và trạng thái post |
| Value type | Planned, posted, ordinary, special, unplanned, revaluation… |
| Tài khoản | Đủ APC, accumulated depreciation và các điều chỉnh liên quan |
| Tình trạng chứng từ | Xét đảo, điều chỉnh và bút toán còn hiệu lực |
| Phạm vi báo cáo | Cùng selection, dấu và cách tổng hợp |

So area 30 NBV 90 với ledger 0L NBV 96 ở cuối năm chính sẽ thấy chênh lệch 6, nhưng đó là hai valuation khác nhau. Nó chưa chứng minh dữ liệu sai.

Tương tự, lấy planned depreciation cả năm 30 so với posted tháng 1 của ledger 2L là 2,5 cũng là so khác phạm vi.

### 11.3. Chứng minh theo một kỳ

Với tháng 1 của ca chính, hồ sơ đối chiếu cần cho thấy:

1. Asset master: 01 có life 5, 30 có life 4, start date đúng.
2. FI-AA: mức tháng cần post lần lượt 2 và 2,5 theo dữ liệu ca.
3. Log xử lý: đúng company code, năm/kỳ, asset và các valuation liên quan.
4. Journal: ledger 0L có Nợ DEP_EXP/Có ACC_DEP 2; ledger 2L có 2,5.
5. Báo cáo tài sản: APC 120 ở mỗi valuation; NBV sau post lần lượt 118 và 117,5.
6. Area 60: chênh lệch NBV -0,5 theo công thức, không có bộ journal độc lập trong ca.

Nếu một bước chưa có bằng chứng, báo rõ bước còn thiếu thay vì kết luận chung “khấu hao đúng”.

### 11.4. Khi planned và posted khác nhau

Các nguyên nhân cần phân loại:

- Chưa đến kỳ cần post hoặc mới xem kế hoạch cả năm.
- Run chưa thực hiện, chạy test hoặc có lỗi/chỉ xử lý một phần.
- Terms hoặc giao dịch được cập nhật sau lần post gần nhất.
- Đã tính lại kế hoạch nhưng chưa post chênh lệch theo quy trình.
- Báo cáo lấy khác area, ledger, currency hoặc key date.
- Có bút toán đảo/điều chỉnh chưa được đưa vào cầu nối.

Không tự post thủ công chi phí và accumulated depreciation để “bù số” trước khi hiểu trạng thái FI-AA. Việc đó có thể làm G/L nhìn đúng tổng nhưng asset subledger và lịch khấu hao tiếp theo sai.

## 12. Chẩn đoán cấu hình và dữ liệu

| Hiện tượng | Bằng chứng xem trước | Hướng kiểm tra |
|---|---|---|
| Area không xuất hiện trên asset | Chart, asset class, activation và master | Area không áp dụng hoặc dữ liệu asset chưa phù hợp |
| Area 30 có life giống 01 ngoài ý định | Defaults, transfer of terms, maintenance level | Terms bị nhận giống hoặc default không đúng |
| APC cập nhật thêm area ngoài lựa chọn | Transfer logic và chứng từ | Area phụ nhận giá trị theo thiết kế |
| Area GROUP tính đúng nhưng vào ledger LOCAL | Principle/ledger group, posting document | Ánh xạ sai đích, không phải lỗi phép chia |
| Có planned nhưng không có journal | Run status, kỳ, log và posting behavior | Chưa post hoặc area chỉ reporting |
| Khấu hao năm đầu lệch một tháng | Asset value date, start date và period control | Không vội đổi useful life |
| NBV real area bị âm | Key, giới hạn và giao dịch bổ sung | Xem quy tắc kết thúc, value rules và dữ liệu |
| Derived NBV âm | Formula, purpose và dấu | Có thể là chênh lệch hợp lệ, không phải lỗi asset |
| Derived area làm real values khác kỳ vọng | Formula và NBV checks/reporting behavior | Xem ràng buộc liên quan, không chỉ công thức |
| Run lỗi đối tượng nhận chi phí | Cost center/object, thời gian hiệu lực và khóa | Sửa assignment đúng nguồn |
| Run lỗi tài khoản | Account determination, area và asset class | Thiếu/sai tài khoản của đúng nghiệp vụ |
| Sửa key nhưng số chưa đổi | Phạm vi thay đổi và recalculation | Không giả định Customizing đã sửa mọi active asset |
| Đổi life làm năm trước còn mở thay đổi | Intervals và fiscal year status | Xem phạm vi thời gian và cách tính lại |
| USD không khớp báo cáo quy đổi | Currency type, nguồn/ngày tỷ giá | Phân biệt lịch sử và quy đổi tại ngày |
| Tổng đầu tư bị gấp đôi | Selection area/ledger và cách cộng | Không cộng hai valuation đầy đủ thành một tài sản |

Thứ tự xử lý nên đi từ dữ kiện và scope tới dữ liệu chủ, phương pháp tính, mapping, rồi trạng thái posting. Đổi nhiều tham số cùng lúc làm khó xác định nguyên nhân.

### 12.1. Lỗi life bị nhận giống nhau

Nếu GROUP cần 4 năm nhưng master đang có 5, hãy xác định:

- Giá trị default tại class có đúng không.
- Area 30 có bị buộc nhận terms từ nguồn khác không.
- Trường có được bảo trì ở cấp asset hay chỉ tại cấp class/main number không.
- Thay đổi trước đó có đúng interval và asset/subnumber không.

Không chỉ mở quyền sửa một field để vượt khóa nếu chính quy tắc identical đang sai thiết kế. Cần sửa quan hệ và kiểm chứng ảnh hưởng lên asset liên quan.

### 12.2. Lỗi ledger bị nhận hai bộ giá trị

Nếu một ledger có khấu hao 4,5 trong tháng đầu của ca thay vì 2 hoặc 2,5, kiểm tra document và mapping. Có thể cả hai area đang gửi giá trị đầy đủ vào cùng phạm vi hoặc có posting thủ công trùng.

Không xóa một area bất kỳ để làm giảm tổng. Phải hiểu vai trò của mỗi area, đích ledger và các document đã được tạo. Sửa cấu hình tương lai không tự xóa bút toán đã post sai.

### 12.3. Lỗi kỳ hoặc cost center

Mức tính đúng nhưng post lỗi do kỳ hoặc CC410 bị khóa vẫn chưa phải kết quả hoàn tất. Xác nhận ngày, kỳ và hiệu lực assignment theo nghiệp vụ. Không chuyển chi phí sang kỳ khác hoặc cost center khác chỉ để tránh thông báo.

Sau xử lý lỗi, đọc lại log và journal. Không suy việc thông báo đỏ biến mất đồng nghĩa mọi asset/valuation đã post đủ.

## 13. Cách lập hồ sơ kiểm chứng cấu hình

Một hồ sơ đủ dùng cho người khác tiếp nhận nên gồm:

| Thành phần | Nội dung tối thiểu |
|---|---|
| Yêu cầu | Valuation, căn cứ chính sách, life/method, currency và nhu cầu G/L |
| Ma trận | Area, loại, accounting principle, ledger group, posting behavior |
| Quan hệ | APC adoption, terms adoption, derived formula và ràng buộc identical |
| Default và master | Asset class, key, life, scrap/start date, maintenance level |
| Tài khoản | APC, accumulated depreciation, expense và assignment |
| Dữ liệu mẫu | Asset, giá trị, ngày, trạng thái đầu kỳ và phát sinh |
| Kỳ vọng | Phép tính tay theo kỳ/năm và expected journal |
| Kết quả | FI-AA values, log, journal và cầu nối |
| Ngoại lệ | Chênh lệch được giải thích, nguồn sửa và kết quả sau xử lý |

Các ca nên bao phủ khác biệt thật: life khác nhau, ngày giữa năm, area chỉ reporting, currency phụ nếu dùng, terms nhận giống/khác, phát sinh theo valuation và thay đổi ước tính có interval.

Không cần mở rộng ngay tới mọi phương pháp thuế hoặc revaluation nếu không thuộc phạm vi áp dụng. Cần đủ ca chứng minh thiết kế hiện tại, rồi bổ sung khi có yêu cầu nghiệp vụ mới.

## 14. Bài tập thực hành

Mỗi bài độc lập. Đơn vị triệu VND; không thuế, tỷ giá, scrap value, phát sinh bổ sung hay giảm tài sản trừ khi được nêu. Năm có 12 kỳ tháng, khấu hao đường thẳng đủ kỳ theo dữ kiện.

### Bài 1 — Nhận diện sai suy luận

Đánh giá đúng/sai và nêu thông tin cần kiểm tra:

1. Area 01 luôn là local GAAP và luôn post vào 0L.
2. Hai area đều APC 120 nghĩa là doanh nghiệp mua tài sản trị giá 240.
3. Area real luôn post G/L.
4. Area có planned depreciation 30 nghĩa là G/L đã có expense 30.
5. Nhận cùng APC bắt buộc useful life giống nhau.
6. Derived NBV âm luôn là lỗi tài sản bị khấu hao dưới 0.
7. Recalculation kế hoạch đồng nghĩa đã post đủ chênh lệch.

### Bài 2 — Hai valuation, một tài sản

Công ty C520 có tài sản APC 180, bắt đầu 01/01/N. LOCAL dùng area 01, life 6 năm, ledger 0L; GROUP dùng area 30, life 5 năm, ledger 2L. Area 60 chỉ reporting, công thức 30 - 01. Hai real area khấu hao từ APC, không scrap value, không dưới 0.

Yêu cầu:

- Tính khấu hao tháng, 6 tháng và năm của từng real area.
- Tính NBV sau 6 tháng và cuối năm.
- Tính chênh lệch NBV cuối năm ở area 60.
- Nêu bút toán tháng đầu theo ledger.
- Giải thích có post thêm 6 chênh lệch cuối năm từ area 60 vào 2L không.

### Bài 3 — Ngày bắt đầu và period control

Tài sản APC 96, life 4 năm, giá trị tháng đủ là 2. Asset value date 15/09/N.

So sánh hai nhánh: tính từ tháng 9 và tính từ tháng 10. Tính khấu hao năm đầu và NBV cuối năm. Nếu hệ thống cho số năm đầu 6, có đủ bằng chứng kết luận life sai không?

### Bài 4 — Terms bị nhận giống nguồn

Dùng dữ kiện APC 180 của Bài 2. Sau tạo asset, kiểm tra master thấy cả area 01 lẫn 30 đều life 6 năm. Area 30 đáng lẽ là 5 năm, nhưng transfer of terms đang buộc giống nguồn area 01.

Tính sai lệch khấu hao năm GROUP và NBV GROUP cuối năm so với yêu cầu. Nêu những đối tượng cần kiểm tra trước sửa, và vì sao chỉ nhập bút toán expense bổ sung không giải quyết gốc.

### Bài 5 — APC khác nhau

Một tài sản LOCAL APC 120/life 5 năm và GROUP APC 132/life 4 năm, đều đủ năm. Derived reporting dùng GROUP - LOCAL.

Tính chênh lệch APC, mức khấu hao lũy kế dương và NBV cuối năm. Giải thích vì sao GROUP có depreciation lớn hơn mà NBV vẫn cao hơn.

### Bài 6 — Thay ước tính có hiệu lực tương lai

Tài sản APC 240 đã khấu hao hai năm, mỗi năm 48, lũy kế 96. Từ đầu năm thứ ba, chính sách được duyệt yêu cầu phân bổ **NBV còn lại trong 6 năm**, không tính lại hai năm trước.

Tính NBV đầu năm thứ ba, khấu hao năm/tháng mới và NBV sau năm thứ ba. So sánh với cách lấy APC 240 chia tổng life 8 năm. Nêu điều phải kiểm chứng về key và interval để kết quả SAP đúng yêu cầu.

### Bài 7 — Planned và posted không bằng nhau

Dùng ca chính APC 120, GROUP life 4 năm, tháng đủ 2,5. Đến cuối tháng 6, báo cáo kế hoạch cho cả năm 30; journal ledger 2L đang có posted depreciation lũy kế 12,5. Không có phát sinh bổ sung hoặc thay đổi policy theo đề.

Tính mức lũy kế kỳ vọng sau 6 tháng và chênh lệch cần giải thích. Nêu ít nhất bốn bằng chứng cần xem trước khi quyết định cách xử lý. Có được post thủ công ngay 17,5 vì lấy 30 - 12,5 không?

## 15. Tự đối chiếu

### Đối chiếu Bài 1

| Câu | Kết luận | Lý do |
|---|---|---|
| 1 | Sai | Mã area không quyết định nguyên tắc/ledger cố định |
| 2 | Sai | Hai góc nhìn của cùng tài sản, không cộng thành hai lần mua |
| 3 | Sai | Loại real và posting behavior là hai thuộc tính cần xem riêng |
| 4 | Sai | Planned khác posted; cần log và journal |
| 5 | Sai | APC và terms là hai luồng khác nhau |
| 6 | Sai | Derived difference có thể âm dù NBV hai real area đều dương |
| 7 | Sai | Tính lại kế hoạch chưa chứng minh journal đã được tạo |

### Đối chiếu Bài 2

| Chỉ tiêu | LOCAL/01 | GROUP/30 |
|---|---:|---:|
| Life tháng | 72 | 60 |
| Khấu hao tháng | 2,5 | 3 |
| Khấu hao 6 tháng | 15 | 18 |
| NBV sau 6 tháng | 165 | 162 |
| Khấu hao năm | 30 | 36 |
| NBV cuối năm | 150 | 144 |

Chênh lệch NBV GROUP - LOCAL cuối năm là 144 - 150 = -6. Chênh lệch mức khấu hao dương là +6; APC difference bằng 0.

Tháng đầu, ledger 0L: Nợ chi phí khấu hao/Có lũy kế 2,5; ledger 2L: tương tự 3. Area 60 của đề không post nên không tạo thêm expense 6 cuối năm vào 2L. Ledger 2L đã có giá trị đầy đủ theo GROUP nếu post đủ các tháng.

### Đối chiếu Bài 3

| Nhánh | Số tháng năm đầu | Khấu hao | NBV cuối năm |
|---|---:|---:|---:|
| Bắt đầu tháng 9 | 4 | 8 | 88 |
| Bắt đầu tháng 10 | 3 | 6 | 90 |

Số 6 có thể đúng với quy tắc tháng sau. Cần xem key, period control, asset value date, start date và kỳ báo cáo trước khi kết luận life sai.

### Đối chiếu Bài 4

Yêu cầu GROUP đúng là 180/5 = 36 năm, NBV cuối năm 144. Terms sai 6 năm tạo depreciation 180/6 = 30, NBV 150.

~~~text
Khấu hao GROUP thiếu theo kế hoạch = 36 - 30 = 6
NBV GROUP đang cao hơn yêu cầu = 150 - 144 = 6
~~~

Kiểm tra chart/area, terms adoption và identical, defaults của class, maintenance level, master/interval và dữ liệu đã post. Cần sửa nguyên nhân terms bằng chức năng được hỗ trợ, tính lại và xử lý chênh lệch theo quy trình.

Post tay expense 6 có thể làm G/L khớp nhất thời nhưng FI-AA vẫn tính sai ở các kỳ sau và không phản ánh đúng master. Chưa biết trạng thái posted thì cũng chưa được coi 6 là số phải post ngay.

### Đối chiếu Bài 5

LOCAL: depreciation 24, NBV 96. GROUP: depreciation 33, NBV 99.

~~~text
APC difference = 132 - 120 = 12
Accumulated depreciation difference, mức dương = 33 - 24 = 9
NBV difference = 99 - 96 = 3
12 - 9 = 3
~~~

GROUP khấu hao cao hơn 9 nhưng APC cũng cao hơn 12, nên NBV còn cao hơn 3. Cần phân tích cả nguyên giá và khấu hao, không chỉ một cột.

### Đối chiếu Bài 6

~~~text
NBV đầu năm thứ ba = 240 - 96 = 144
Khấu hao năm mới = 144 / 6 = 24
Khấu hao tháng mới = 24 / 12 = 2
NBV cuối năm thứ ba = 144 - 24 = 120
~~~

Lấy 240/8 = 30 không thực hiện đúng yêu cầu “NBV còn lại trong 6 năm”. Phải kiểm chứng method/base phù hợp phân bổ phần còn lại, interval có hiệu lực từ đầu năm thứ ba, không sửa hai năm trước theo đề, và không tác động area khác ngoài quyết định.

Không mặc định đổi một field total life là đủ; xem calculation trace và kế hoạch nhiều kỳ sau thay đổi.

### Đối chiếu Bài 7

Mức kỳ vọng sau 6 tháng là 6 × 2,5 = 15. Posted 12,5 thiếu 2,5 so với mức lũy kế kỳ vọng, nhưng cần giải thích nguyên nhân trước xử lý.

Bằng chứng nên xem gồm:

- Area/accounting principle và ledger/currency của hai báo cáo.
- Kỳ, key date và loại planned/posted đang chọn.
- Log của các lần chạy và phạm vi asset/valuation.
- Start date và terms thực trên master.
- Journal từng kỳ, chứng từ đảo và trạng thái còn hiệu lực.
- Lịch post hoặc lỗi tài khoản/account assignment nếu có.

Không post 17,5 bằng phép 30 - 12,5 vì 30 là kế hoạch cả năm, không phải mức phải post tới tháng 6. Số 2,5 cũng chỉ là chênh lệch số học theo dữ kiện; cách post hoặc chạy lại phải theo nguyên nhân và chức năng được hỗ trợ.

## 16. Tiêu chí hoàn thành thiết lập

Một cấu hình depreciation area được kiểm chứng khi mục đích định giá, nguồn giá trị, terms, đích G/L và kết quả số học nối được với nhau bằng bằng chứng. Chỉ tạo được mã area hoặc lưu được master chưa đủ.

Với ca chính, mỗi ledger có APC 120 theo valuation tương ứng, khấu hao năm đủ lần lượt 24 và 30, NBV cuối năm 96 và 90. Area 60 chỉ reporting chênh lệch NBV -6, không tạo thêm bộ chi phí. Hồ sơ phải phân biệt được số kế hoạch, số đã post và những thay đổi có hiệu lực theo thời gian để người vận hành kỳ sau tiếp tục kiểm tra đúng phạm vi.

