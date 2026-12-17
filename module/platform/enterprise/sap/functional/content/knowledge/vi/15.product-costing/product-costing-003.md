# Thiết lập hoặc kiểm tra cost component structure

## 1. Cost component structure trả lời câu hỏi gì?

Một cost estimate có tổng giá thành 154.500 VND cho một sản phẩm chưa đủ giải thích chi phí đến từ đâu. Nhà quản trị có thể cần biết phần nguyên liệu, bao bì, nhân công, máy, dịch vụ ngoài và overhead. Kế toán cần biết những thành phần nào thuộc phạm vi đánh giá tồn kho. Người triển khai cần kiểm liệu chi phí của bán thành phẩm có được giữ nguyên nguồn gốc khi đưa lên thành phẩm.

**Cost component structure** là cấu hình tổ chức kết quả costing thành các nhóm chi phí có ý nghĩa. **Cost component split** là kết quả số tiền đã được phân vào những nhóm đó cho một cost estimate cụ thể.

Ví dụ:

| Góc nhìn | Câu hỏi |
|---|---|
| Itemization | Dòng nguyên liệu, hoạt động hoặc overhead nào tạo ra chi phí? |
| Cost component split | Các dòng đó cộng thành bao nhiêu nguyên liệu, nhân công, máy và overhead? |
| Cost component view | Trong mục đích hiển thị hoặc định giá đang chọn, những phần chi phí nào được đưa vào? |
| Giá trên material master | Kết quả nào đã được phép cập nhật theo quy trình price update? |

Một structure thiết lập đúng phải giúp đối chiếu từ chi tiết đến nhóm mà không làm mất hoặc cộng trùng chi phí. Nó cũng phải phù hợp với yêu cầu rollup, fixed/variable, main/auxiliary split và các quy trình tiêu thụ dữ liệu.

SAP định nghĩa cost component là nhóm cost elements, có thể kèm origin groups để chia nhỏ nguồn chi phí. Cost components được tập hợp trong một cost component structure và được sử dụng khi tạo cost component split. [SAP – Cost Component](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/b1a2d553088f4308e10000000a174cb4.html)

Bài học này hướng dẫn thiết kế và kiểm tra cấu hình trong phạm vi SAP Functional. Trọng tâm là nối yêu cầu nghiệp vụ, cấu hình, dữ liệu đầu vào và kết quả costing. Không cần bắt đầu bằng một danh sách thao tác màn hình trước khi hiểu ý nghĩa từng cờ.

## 2. Phạm vi và điều kiện trước khi thao tác

Không có bộ tình huống thực hành riêng được giao cho bài này. Các mã ZC01, P-100, S-100, FG-200 và các dải account dưới đây là ví dụ giả lập của bài học; chúng không phải cấu hình chuẩn SAP và không biểu thị dữ liệu của một doanh nghiệp thực tế.

Trước khi cấu hình hoặc kiểm tra một môi trường, xác định:

- SAP S/4HANA Cloud Public Edition, Private Edition hay on-premise; release và phạm vi được kích hoạt.
- Mục đích costing: standard cost estimate, simulation, inventory cost estimate hay mục đích khác.
- Company code, plant, costing variant, valuation view và ngày hiệu lực.
- Main cost component structure và auxiliary structure nếu sử dụng.
- Chart of accounts và các accounts/cost elements được dùng.
- Có primary cost component split, cost center activity price split hoặc transfer structure hay không.
- Có phụ thuộc tới Material Ledger/Actual Costing, Profitability Analysis hoặc COGS split hay không.

Trong nhiều hệ thống on-premise/private, có thể gặp transaction **OKTZ** và đường IMG thuộc Product Cost Planning → Basic Settings for Material Costing → Define Cost Components/Define Cost Component Structure. Tên menu có thể khác theo release. Trong Public Edition, dùng configuration activity được hệ thống cung cấp và quyền cấu hình tương ứng, không giả định transaction SAP GUI của on-premise luôn có sẵn. SAP có tài liệu riêng cho configuration environment và hoạt động Define Cost Component Structure trong Public Edition. [SAP – Cost Components, Cloud](https://help.sap.com/docs/sap_s4hana_cloud/7f47a6d9441c46ac86c96fd27f6015f0/82a6d7531a4d414de10000000a174cb4.html)

Việc truy cập màn hình cấu hình không chứng minh người dùng có quyền sửa production. Phải làm theo quy trình change của môi trường. Nếu nhiệm vụ là kiểm tra, ưu tiên đọc cấu hình và chạy costing thử trong phạm vi được giao.

## 3. Những khái niệm cần phân biệt

### 3.1. Cost element/account và cost component

Cost element/account xác định bản chất của dòng chi phí trong luồng định khoản hoặc phân bổ. Cost component là nhóm dùng trình bày và phân tích kết quả costing. Một component có thể nhận nhiều accounts.

Ví dụ giả lập:

| Account hoặc cost element logic | Ý nghĩa nguồn | Cost component nhận |
|---|---|---|
| 510100 | Tiêu hao nguyên liệu chính | 10 – Nguyên liệu |
| 510200 | Tiêu hao bao bì | 20 – Bao bì |
| 910100 | Phân bổ hoạt động nhân công | 30 – Nhân công |
| 910200 | Phân bổ hoạt động máy | 40 – Máy |
| 520100 | Công đoạn thuê ngoài | 50 – Dịch vụ ngoài |
| 920100 | Overhead vật liệu | 60 – OH vật liệu |
| 920200 | Overhead sản xuất | 70 – OH sản xuất |
| 930100 | Khoản S&A trong ví dụ costing | 80 – Bán hàng và quản lý |

Các mã account ở đây chỉ để minh họa mapping. Không tạo account mới chỉ vì báo cáo cần tách nhóm nếu origin group hoặc thiết kế hiện tại đã giải quyết được yêu cầu.

Trong S/4HANA, cách quản trị G/L và cost element phải theo loại account và thiết kế FI/CO của môi trường. Không suy từ số đầu của account giả lập rằng đó là loại account chuẩn.

### 3.2. Cost element group và cost component group

Cost element group gom các cost elements cho các mục đích lựa chọn hoặc báo cáo khác nhau. Cost component group phục vụ cách nhóm cost components trong các chức năng có hỗ trợ. Chúng không tự thay assignment account-to-component.

Một component group hiển thị đúng tên không bảo đảm từng source account đã được gán đúng. Reviewer vẫn phải đọc rule mapping thực tế.

### 3.3. Structure và split

Structure là quy tắc. Split là kết quả của quy tắc trên một cost estimate.

Có cấu hình structure không đồng nghĩa cost estimate cũ đã được tính lại. Đổi mô tả component không làm chi phí nguồn thay đổi. Đổi assignment accounts có thể làm các lần costing mới phân nhóm khác, nhưng không được suy rằng mọi kết quả đã lưu hoặc standard price đã cập nhật theo cấu hình mới.

### 3.4. View và tổng

View quyết định phần chi phí nào được đưa vào góc nhìn đang chọn. Không so số của hai view khác nhau rồi kết luận mất chi phí.

Ví dụ, tổng gồm bán hàng và quản lý có thể cao hơn view cost of goods manufactured. Một phần chi phí không xuất hiện trong view tồn kho có thể là do chủ đích cấu hình, không phải do dòng nguồn bị mất.

SAP mô tả cost component views cho các mục đích như cost of goods manufactured, cost of goods sold và stock valuation. View dùng cho stock valuation có vai trò trong phần chi phí được chuyển vào giá theo quy trình tương ứng. [SAP – Cost Component Views in Material Costing](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/b4a2d553088f4308e10000000a174cb4.html)

## 4. Chuyển yêu cầu báo cáo thành thiết kế

Không bắt đầu bằng cách sao chép structure nhiều component nhất. Trước hết, hỏi từng nhóm sử dụng dữ liệu cần ra quyết định gì.

| Yêu cầu | Câu hỏi thiết kế |
|---|---|
| Theo dõi nguyên liệu và bao bì riêng | Có accounts riêng hay cần origin group? |
| Tách nhân công và máy | Activity types đang sử dụng allocation accounts nào? |
| Theo dõi overhead | Dòng overhead dùng credit cost element/account nào? |
| Đọc nguồn gốc bán thành phẩm | Rollup có giữ split của lower-level material không? |
| Phân tích fixed/variable | Dữ liệu nguồn và cấu hình có cung cấp cách tách đó không? |
| So sánh COGM và tổng có S&A | Component attributes và views nào thể hiện hai góc nhìn? |
| Xem wages, energy, depreciation trong activity price | Có cần primary cost component split và transfer structure không? |
| COGS split ra G/L | Cost splitting profile và target accounts có được cấu hình riêng chưa? |
| Actual cost breakdown | Actual cost component split đã được kích hoạt và kiểm theo kỳ chưa? |

Một yêu cầu báo cáo nên có định nghĩa, owner, ví dụ số và tiêu chí đạt. “Muốn xem chi phí nhân công” còn thiếu câu hỏi: nhân công trực tiếp theo activity allocation hay primary wages nằm trong giá máy? Hai yêu cầu có thể cần hai split khác nhau.

Không đưa mọi chiều phân tích vào component. Plant, profit center, material group hoặc supplier có thể được phân tích bằng chiều dữ liệu khác. Component nên giữ ý nghĩa ổn định của loại chi phí, tránh tạo một component cho mỗi nhà cung cấp hoặc sản phẩm.

## 5. Thiết kế danh sách component và thuộc tính

### 5.1. Bảng thiết kế trước khi cấu hình

Ví dụ ZC01:

| Component | Tên | COGM trong ví dụ | Stock valuation trong ví dụ | Rollup | Nguồn chính |
|---|---|---|---|---|---|
| 10 | Nguyên liệu | Có | Có | Có | Account 510100 hoặc rule origin tương ứng |
| 20 | Bao bì | Có | Có | Có | Account 510200 |
| 30 | Nhân công | Có | Có | Có | Activity allocation 910100 |
| 40 | Máy | Có | Có | Có | Activity allocation 910200 |
| 50 | Dịch vụ ngoài | Có | Có | Có | Account 520100 |
| 60 | OH vật liệu | Có | Có | Có | Overhead 920100 |
| 70 | OH sản xuất | Có | Có | Có | Overhead 920200 |
| 80 | Bán hàng và quản lý | Không | Không | Không trong ví dụ | Account 930100 |

Đây là policy cho ví dụ lớp học. Việc một loại chi phí có được đưa vào tồn kho trong doanh nghiệp phải được bộ phận có thẩm quyền xác nhận theo phạm vi kế toán áp dụng, không lấy bảng này làm kết luận pháp lý hoặc kế toán cho mọi công ty.

### 5.2. Full costs không đồng nghĩa luôn gồm S&A

Trong thuộc tính component, “full costs” thường nói tới việc chứa cả fixed và variable amounts. Nó không tự có nghĩa component được đánh dấu S&A hay được đưa vào mọi view.

Cần tách ba câu hỏi:

1. Component giữ variable hoặc cả fixed và variable?
2. Component thuộc COGM, S&A hay nhóm liên quan khác?
3. Component có được đưa vào stock valuation hoặc view đang xét không?

Trong ví dụ, nhân công và máy có cả fixed/variable và thuộc COGM. S&A cũng có thể có fixed/variable nhưng không được đưa vào stock valuation theo policy của ví dụ.

### 5.3. Ý nghĩa cờ rollup

Rollup quyết định chi phí của component có được chuyển lên cost estimate của cấp vật tư cao hơn theo logic cấu hình hay không. Nó không phải nút đổi đơn giá hoặc thay BOM.

Các chi phí thuộc COGM thường cần được giữ trong chuỗi rollup để thành phẩm phản ánh nguồn gốc chi phí. S&A có thể được xử lý khác theo mục đích. Reviewer phải xác nhận thiết kế và chạy ví dụ đa cấp thay vì chỉ nhìn checkbox.

### 5.4. Giới hạn số component phụ thuộc phiên bản

Tài liệu SAP cho các thế hệ sản phẩm có thể mô tả dung lượng cost fields khác nhau. Nếu component lưu full costs, hệ thống cần trường cho fixed amounts; số component có thể cấu hình vì vậy không chỉ là số dòng mong muốn.

Không áp dụng một con số giới hạn đọc từ tài liệu của release khác. Kiểm tài liệu và khả năng của đúng hệ thống trước khi mở rộng. Thiết kế tốt cũng không nên dùng hết dung lượng chỉ để tạo các nhóm ít giá trị phân tích.

## 6. Assignment account/cost element và origin group

### 6.1. Assignment phải giải thích từng dòng có giá trị

Bảng assignment nên ghi:

- structure và component nhận;
- chart of accounts;
- account/cost element từ–đến khi dùng interval;
- origin group hoặc điều kiện khác nếu có;
- mục đích của rule;
- source item mẫu;
- kết quả expected.

Một interval rất rộng có thể làm nhiều loại chi phí vào cùng component ngoài dự kiến. Một khoảng bị hở có thể để source account mới không được phân nhóm. Một rule bị chồng cần được phân tích theo logic chuẩn của hệ thống, không đoán rằng “dòng đầu luôn thắng”.

Không yêu cầu mọi account trên toàn chart phải được gán vào structure. Phải bao phủ đúng những nguồn chi phí liên quan tới costing trong phạm vi đang dùng.

### 6.2. Origin group bổ sung chi tiết trong cùng account

Giả sử nguyên liệu chính và bao bì cùng dùng một consumption account. Nếu chỉ gán account đó vào component 10 thì cả hai vào nguyên liệu. Nếu yêu cầu cần tách bao bì, có thể dùng origin group theo thiết kế và dữ liệu material liên quan.

Ví dụ logic:

| Account | Origin group | Component |
|---|---|---|
| 510000 | RAW | 10 – Nguyên liệu |
| 510000 | PACK | 20 – Bao bì |

RAW và PACK là nhãn giả lập. Phải xác định field nguồn, origin group thực tế của material và rule assignment trong cấu hình. Không suy origin group từ material description.

Nếu material chưa được điền origin group, dòng có thể đi theo rule tổng quát hoặc gặp lỗi tùy cấu hình. Bài kiểm cần có cả trường hợp thiếu origin group để chứng minh hệ thống không phân nhóm ngoài chủ đích.

### 6.3. Khi nào không sửa account determination?

Nếu itemization đã định khoản vào đúng consumption account nhưng bị gom sai component, kiểm assignment structure trước. Đổi account determination chỉ để báo cáo đổi cột có thể làm sai FI/CO.

Ngược lại, nếu source account thực sự sai, sửa structure để “che” account đó vào component đúng sẽ làm báo cáo trông hợp lý nhưng không giải quyết lỗi định khoản.

Cần phân biệt:

| Dấu hiệu | Lớp kiểm |
|---|---|
| Amount đúng, source account đúng, component sai | Assignment account/origin → component |
| Source account sai | Account determination hoặc dữ liệu nguồn |
| Quantity hoặc rate sai | BOM, routing, valuation hoặc activity price |
| Overhead amount sai | Costing sheet, base, rate, condition liên quan |
| Component đúng, view không thấy | Attributes và view |
| Cost estimate dùng structure khác | Assignment tổ chức, variant, ngày |

## 7. Chọn đúng structure theo tổ chức, variant và thời gian

### 7.1. Có structure chưa đủ để hệ thống sử dụng nó

Một structure ZC01 có đủ components và accounts vẫn có thể không xuất hiện trong cost estimate nếu assignment không đúng. Cần kiểm chuỗi:

~~~text
Cost estimate
  → company code / plant
  → costing variant và mục đích costing
  → ngày hiệu lực và ngữ cảnh valuation
  → main structure, auxiliary structure nếu có
  → assignment accounts/origins
  → cost component split
~~~

SAP mô tả việc chọn structure trong material costing qua company code, plant và costing variant. Với standard cost estimate trong cùng company code, phải lưu ý yêu cầu dùng nhất quán structure giữa các costing variants để phục vụ chuyển kết quả giữa plants. Với những mục đích khác, phạm vi assignment có thể khác. [SAP – Cost Components](https://help.sap.com/docs/SAP_ERP/6fe2dad9dab7486fb4469d13552824f2/82a6d7531a4d414de10000000a174cb4.html)

Không áp một mô hình assignment cũ cho mọi trường hợp parallel valuation hoặc ledger-specific costing mới. Nếu môi trường sử dụng khả năng đó, phải ghi rõ valuation/ledger và kiểm đúng tài liệu release.

### 7.2. Ngày hiệu lực

Nếu doanh nghiệp muốn đổi cấu trúc từ đầu năm sau, cần thiết kế thời gian hiệu lực và migration để các cost estimates đã lưu vẫn có ý nghĩa. Không đổi tên component “Nhân công” thành “Năng lượng” rồi dùng lại mã đó mà không đánh giá lịch sử và downstream.

SAP có mô tả cấu trúc có hiệu lực theo thời gian, cho phép dùng cấu trúc thay thế từ một ngày mà không phá cách diễn giải kết quả đã lưu. [SAP – Cost Component Structure](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/aea2d553088f4308e10000000a174cb4-44.html?locale=en-US)

Bằng chứng assignment cần gồm company code, plant, variant, validity, main/auxiliary structures và change reference. Ảnh chụp riêng header ZC01 không chứng minh assignment.

### 7.3. Main và auxiliary

Nếu tạo song song hai split, main split được xác định theo cấu hình và có vai trò trong price update của standard cost estimate. Auxiliary split phục vụ góc nhìn bổ sung. “Main” không tự đồng nghĩa COGM và “auxiliary” không tự đồng nghĩa primary: phải đọc assignment thực tế.

Khi so số, chọn cùng scope. Hai split có thể phân loại cùng tổng chi phí theo hai logic khác nhau; không cộng main và auxiliary thành một tổng giá thành mới.

## 8. Quy trình thiết lập hoặc kiểm tra cấu hình

### Bước 1 — Lập bảng yêu cầu và baseline

Ghi tại sao cần mỗi component, nguồn chi phí dự kiến, cờ COGM/S&A, stock valuation, rollup, fixed/variable và nơi tiêu thụ. Lấy một số cost estimates hiện tại làm baseline nếu đang sửa cấu hình.

Nếu chỉ được giao kiểm tra, ghi cấu hình hiện có và sai khác với yêu cầu, không tự thay đổi.

### Bước 2 — Tạo hoặc chọn structure trong môi trường được phép

Dùng công cụ cấu hình được hỗ trợ cho deployment. Chọn namespace và mã theo quy tắc dự án. Đặt description đủ rõ để người khác phân biệt COGM split với primary split hoặc structure của mục đích khác.

Không sao chép structure chuẩn rồi sửa hàng loạt mà không đánh giá accounts, chart of accounts và assignments của môi trường.

### Bước 3 — Định nghĩa components và attributes

Nhập danh sách component và xác nhận các thuộc tính:

- Loại chi phí và mục đích phân tích.
- Cách giữ fixed và variable costs.
- COGM hoặc S&A.
- Tính liên quan tới stock valuation và các loại inventory valuation được dùng.
- Rollup.
- Initial split, component group hoặc thuộc tính khác nếu chức năng áp dụng.

Không đánh dấu tất cả các cờ để “đủ”. Mỗi cờ cần một lý do nghiệp vụ và một phép kiểm.

### Bước 4 — Gán accounts/cost elements và origins

Điền intervals và origin conditions theo nguồn dữ liệu thật. Kiểm accounts của materials, internal activities, external activities và overhead. Liên hệ nhóm FI/CO nếu nguồn account chưa được xác nhận.

Trong ví dụ, 910200 phải vào Máy nếu đây là COGM split theo hoạt động. Không đưa nó vào primary “Khấu hao” nếu activity price chứa cả năng lượng, lương và khấu hao mà không có primary split tương ứng.

### Bước 5 — Gán organizational context và costing variant

Xác nhận structure thực sự được chọn cho company code/plant/variant/ngày cần test. Nếu có auxiliary structure, ghi cả hai và mục đích của từng split.

Kiểm các plants tham gia special procurement hoặc transfer of existing cost estimates theo thiết kế. Một cấu trúc ở plant nhận phải tương thích với đường chuyển kết quả đang dùng; không chỉ kiểm plant sản xuất chính.

### Bước 6 — Thiết lập primary split và transfer nếu có yêu cầu

Không thực hiện bước này chỉ vì tên component có chữ “lương” hoặc “máy”. Cần có yêu cầu xem original production factors, nguồn split trong activity price và mapping sang product structure. Nội dung chi tiết ở mục 12.

### Bước 7 — Ghi change và triển khai

Giữ người yêu cầu, owner, approved design, configuration reference và transport/deployment reference. Ghi hệ thống, client hoặc tenant và thời điểm.

Không sửa trực tiếp bảng database để vượt validation. Không dùng việc cấu hình lưu thành công làm bằng chứng costing đã đúng.

### Bước 8 — Chạy costing thử và readback

Dùng material/plant/variant/date/lot size đã thống nhất. Đọc header, log, itemization, cost component split và các views. Không mark/release chỉ để xem split; nhiều phép kiểm có thể thực hiện trên cost estimate thử trước khi tác động standard price.

### Bước 9 — Kiểm phụ thuộc

Nếu phạm vi gồm standard price update, COGS split, profitability hoặc Actual Costing, chạy các kiểm tra riêng tương ứng. Không kết luận các lớp đó đạt chỉ từ kết quả split trong cost estimate.

## 9. Ví dụ đơn cấp: cấu trúc ZC01

### 9.1. Dữ liệu độc lập của bài học

Cost estimate P-100 cho lot size **100 EA**, tiền VND. Các quantities và prices là đầu vào đã được xác nhận cho ví dụ. Không có scrap, co-product, by-product, currency conversion hoặc chi phí ngoài bảng.

| Dòng | Quantity | Rate | Chi phí |
|---|---:|---:|---:|
| Nguyên liệu chính RM-A | 200 KG | 30.000/KG | 6.000.000 |
| Bao bì PACK-B | 100 EA | 5.000/EA | 500.000 |
| Hoạt động nhân công | 50 H | 80.000/H | 4.000.000 |
| Hoạt động máy | 20 H | 150.000/H | 3.000.000 |
| Công đoạn ngoài | 100 EA | 10.000/EA | 1.000.000 |
| OH vật liệu | 10% nguyên liệu chính | Cơ sở 6.000.000 | 600.000 |
| OH sản xuất | 5% nhân công + máy | Cơ sở 7.000.000 | 350.000 |
| S&A của phép costing giả lập | 2% COGM | Cơ sở 15.450.000 | 309.000 |

Các tỷ lệ overhead và S&A chỉ thuộc ví dụ. Cần cấu hình nguồn overhead tương ứng nếu thực hành trên hệ thống; CCS không tự sinh 600.000 hoặc 350.000 từ checkbox.

### 9.2. Kết quả expected theo component

| Component | Chi phí lot 100 EA | Chi phí/EA |
|---|---:|---:|
| 10 – Nguyên liệu | 6.000.000 | 60.000 |
| 20 – Bao bì | 500.000 | 5.000 |
| 30 – Nhân công | 4.000.000 | 40.000 |
| 40 – Máy | 3.000.000 | 30.000 |
| 50 – Dịch vụ ngoài | 1.000.000 | 10.000 |
| 60 – OH vật liệu | 600.000 | 6.000 |
| 70 – OH sản xuất | 350.000 | 3.500 |
| COGM | 15.450.000 | 154.500 |
| 80 – S&A | 309.000 | 3.090 |
| Tổng gồm S&A | 15.759.000 | 157.590 |

Không so tổng lot 15.450.000 với unit cost 154.500 mà bỏ qua lot size. Khi xuất báo cáo, phải ghi đơn vị, price unit và currency.

### 9.3. Phép tính kiểm soát

~~~text
COGM = 6.000.000 + 500.000 + 4.000.000 + 3.000.000
     + 1.000.000 + 600.000 + 350.000
     = 15.450.000 VND

S&A = 15.450.000 × 2%
    = 309.000 VND

Tổng gồm S&A = 15.450.000 + 309.000
              = 15.759.000 VND

COGM/EA = 15.450.000 ÷ 100
         = 154.500 VND/EA
~~~

Nếu hệ thống không tạo S&A theo đúng phạm vi ví dụ, không tự điền một số vào split để làm total khớp. Phải kiểm phần cấu hình tạo chi phí nguồn và mục đích costing.

### 9.4. Các view phải được giải thích theo policy đã cho

Trong ví dụ:

| View hoặc phạm vi | Số tiền lot | Căn cứ |
|---|---:|---|
| COGM | 15.450.000 | Components 10–70 |
| Stock valuation | 15.450.000 | Components 10–70 được policy ví dụ cho vào |
| Tổng phân tích gồm S&A | 15.759.000 | Components 10–80 |

View COGM thấp hơn tổng gồm S&A đúng 309.000. Đây là chênh do phạm vi, không tự là lỗi mất chi phí. Nếu S&A bị đánh dấu stock relevant ngoài policy ví dụ, stock valuation có thể cao hơn 309.000; phải sửa attributes theo thiết kế được duyệt và chạy lại kiểm tra phù hợp.

Price update có prerequisites riêng. Việc có view stock valuation 15.450.000 chưa chứng minh standard price đã được cập nhật hay đã release.

## 10. Kiểm fixed và variable mà không tự suy từ tên

### 10.1. Dữ kiện tách trong ví dụ

Để kiểm phần full costs, giả sử nguồn costing và dữ liệu thử đã cung cấp các phần sau cho lot 100 EA:

| Component | Fixed | Variable | Tổng |
|---|---:|---:|---:|
| Nguyên liệu | 0 | 6.000.000 | 6.000.000 |
| Bao bì | 0 | 500.000 | 500.000 |
| Nhân công | 1.000.000 | 3.000.000 | 4.000.000 |
| Máy | 2.000.000 | 1.000.000 | 3.000.000 |
| Dịch vụ ngoài | 0 | 1.000.000 | 1.000.000 |
| OH vật liệu | 100.000 | 500.000 | 600.000 |
| OH sản xuất | 150.000 | 200.000 | 350.000 |
| COGM | 3.250.000 | 12.200.000 | 15.450.000 |
| S&A | 200.000 | 109.000 | 309.000 |
| Tổng gồm S&A | 3.450.000 | 12.309.000 | 15.759.000 |

Đây là dữ kiện thử, không phải quy tắc rằng nhân công luôn fixed 25% hoặc máy luôn fixed hai phần ba. Trong môi trường thật, phần fixed/variable phải có nguồn tính và giải thích được, chẳng hạn activity price và logic valuation liên quan.

### 10.2. Kiểm ba chiều

~~~text
Fixed + Variable = Total cho từng component

3.250.000 + 12.200.000 = 15.450.000 COGM

3.450.000 + 12.309.000 = 15.759.000 tổng gồm S&A
~~~

Nếu view đang chọn chỉ hiển thị variable COGM, số đúng của ví dụ là 12.200.000. Không kết luận mất 3.250.000 fixed costs khi chính view đã loại chúng khỏi hiển thị.

Nếu design cần full costs nhưng structure chỉ lưu hoặc hiển thị variable theo cấu hình đang chạy, phải xác định thuộc tính và nguồn dữ liệu trước khi sửa. Không đánh dấu “full” rồi tự kỳ vọng hệ thống suy ra split từ tên component.

### 10.3. Giữ cùng scope khi so

So fixed với fixed, variable với variable và total với total. Cần cùng material, plant, costing variant, version, date, lot size và view. Một variance do activity price thay đổi khác với một variance do component mapping.

Nếu tổng activity cost tăng từ 3.000.000 lên 3.300.000 vì rate đổi, không chữa bằng đổi Máy sang Overhead. Structure phân nhóm; nó không thay công thức quantity × price đã tạo chi phí.

## 11. Ví dụ đa cấp: giữ nguồn gốc bán thành phẩm

### 11.1. Đầu vào độc lập

Ví dụ này tách biệt P-100. Không cộng hai ví dụ vào một tổng.

Bán thành phẩm S-100 có COGM cho 1 EA:

| Component | VND/EA |
|---|---:|
| Nguyên liệu | 80.000 |
| Nhân công | 20.000 |
| Máy | 15.000 |
| OH sản xuất | 5.000 |
| Tổng | 120.000 |

FG-200 cần 2 EA S-100, thêm nguyên liệu trực tiếp 30.000, nhân công 10.000, máy 20.000 và OH sản xuất 5.000 cho 1 EA FG-200. Giả sử luồng costing dùng split hợp lệ của S-100 và các components liên quan được roll up.

### 11.2. Kết quả đúng

~~~text
Chi phí 2 S-100 = 2 × 120.000 = 240.000
Nguyên liệu bổ sung = 30.000
Nhân công ở bước FG = 10.000
Máy ở bước FG = 20.000
OH ở bước FG = 5.000

Tổng FG-200 = 305.000 VND/EA
~~~

Split của FG-200:

| Component | Từ 2 S-100 | Phần bổ sung tại FG | Tổng |
|---|---:|---:|---:|
| Nguyên liệu | 160.000 | 30.000 | 190.000 |
| Nhân công | 40.000 | 10.000 | 50.000 |
| Máy | 30.000 | 20.000 | 50.000 |
| OH sản xuất | 10.000 | 5.000 | 15.000 |
| Tổng | 240.000 | 65.000 | 305.000 |

Cột “phần bổ sung tại FG” phục vụ tính toán của ví dụ, không đồng nghĩa tất cả 65.000 đều là upper-level value added trên mọi màn hình SAP. Theo cách phân tích cấp sản xuất, nguyên liệu mua bổ sung 30.000 là material input; hoạt động và overhead ở bước FG tạo 35.000 giá trị hoạt động/overhead tại cấp đang xét. Cần đọc định nghĩa upper/lower level của báo cáo trước khi so.

### 11.3. Vì sao tổng đúng vẫn có thể mất thông tin?

Nếu hệ thống chỉ mang 240.000 của S-100 sang một bucket “bán thành phẩm” thay vì giữ nguồn gốc, FG-200 có thể vẫn tổng 305.000 nhưng không còn cơ cấu 190.000/50.000/50.000/15.000 như yêu cầu.

Cần kiểm:

- Có cost estimate/split hợp lệ của S-100 không?
- Costing có thực sự dùng kết quả đó hay chỉ lấy một price tổng?
- Transfer control, special procurement và lựa chọn nguồn valuation có đúng không?
- Structure và rollup attributes có phù hợp không?
- Có khác variant, date, plant hoặc valuation khiến dùng một kết quả khác không?

Không phải mọi trường hợp dùng giá tổng đều là lỗi. Nếu business design chỉ cần purchased price và không yêu cầu retained split cho một vật tư, kết quả có thể phù hợp. Trong ví dụ này, yêu cầu là giữ nguồn gốc S-100 nên phải kiểm split chi tiết.

SAP mô tả cost rollup là chuyển chi phí đã gom theo component của cấp thấp lên cost estimate cấp cao hơn, để có thể giữ cơ cấu nguồn chi phí qua nhiều cấp sản xuất. [SAP – Concept of Cost Rollup](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/9294d7531a4d414de10000000a174cb4-1373.html?version=2023.latest)

### 11.4. Không cộng trùng costed BOM

Nếu một báo cáo đã có tổng FG-200 305.000 và đồng thời hiển thị S-100 240.000 trong cây BOM, không cộng hai số thành 545.000. Dòng S-100 là thành phần đã nằm trong FG-200.

Khi xuất multilevel data, ghi rõ dòng nào là subtotal và dòng nào là leaf detail. Một spreadsheet cộng tất cả các cấp có thể tạo sai số dù SAP costing đúng.

## 12. Primary cost component split

### 12.1. Nhìn activity cost theo nguồn gốc

Trong COGM split của P-100, nhân công là 4.000.000 và máy là 3.000.000. Hai con số đi từ activity quantity × activity price. Một yêu cầu khác có thể muốn thấy trong các activity prices đó có bao nhiêu wages, energy hoặc depreciation.

Đó là vấn đề của **primary cost component split**. Nó cho phép phân tích chi phí hoạt động nội bộ và process costs theo các yếu tố gốc, thay vì chỉ giữ một bucket của allocation account. SAP mô tả primary split cho các yếu tố như wages, energy và depreciation trong product cost estimate. [SAP – Primary Cost Component Split](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/a8a2d553088f4308e10000000a174cb4-1368.html?version=2023.latest)

Không chỉ đổi tên component “Máy” thành “Khấu hao”. Activity price của máy có thể chứa nhiều yếu tố. Nếu không có dữ liệu primary split ở nguồn và mapping phù hợp, đổi tên chỉ làm sai ý nghĩa.

### 12.2. Các điều kiện cần phối hợp

Một thiết kế primary split thường cần:

- Structure phù hợp trong cost center/process price calculation.
- Dữ liệu kế hoạch và quá trình tính giá hoạt động có split nguồn.
- Product cost component structure được xác định đúng chức năng.
- Transfer structure khi split nguồn và split nhận dùng các structures khác nhau.
- Assignment main/auxiliary được xác nhận.
- Costing thử dùng đúng period, version, activity price và nguồn split.

Tài liệu đào tạo SAP mô tả việc phối hợp cấu trúc tại CO version, price calculation, product structure và transfer mapping; cũng phân biệt main split với auxiliary split. [SAP Learning – Explaining the Cost Component Split](https://learning.sap.com/courses/product-cost-planning-in-sap-s-4hana/explaining-the-cost-component-split)

Một activity price tổng được nhập hoặc đọc thành công không tự chứng minh có primary split dùng được. Cần kiểm dữ liệu nguồn thực tế, không chỉ trường rate.

### 12.3. Ví dụ thay cách nhóm nhưng giữ tổng

Dùng lại activity costs của P-100. Giả sử giá hoạt động nguồn có cơ cấu đã được xác nhận:

| Activity cost | Wages | Energy | Depreciation | Yếu tố CCA khác | Tổng |
|---|---:|---:|---:|---:|---:|
| Nhân công | 3.200.000 | 0 | 0 | 800.000 | 4.000.000 |
| Máy | 600.000 | 900.000 | 1.200.000 | 300.000 | 3.000.000 |
| Tổng | 3.800.000 | 900.000 | 1.200.000 | 1.100.000 | 7.000.000 |

Một primary presentation của toàn bộ COGM có thể là:

| Nhóm hiển thị | Số tiền |
|---|---:|
| Nguyên liệu và bao bì | 6.500.000 |
| Wages trong activities | 3.800.000 |
| Energy trong activities | 900.000 |
| Depreciation trong activities | 1.200.000 |
| Yếu tố CCA khác trong activities | 1.100.000 |
| Dịch vụ ngoài | 1.000.000 |
| OH vật liệu và OH sản xuất | 950.000 |
| Tổng COGM | 15.450.000 |

Bảng là expected result giả lập khi dữ liệu nguồn và cấu hình cung cấp đúng split đó. Overhead vẫn là các khoản overhead theo thiết kế, không tự trở thành toàn bộ primary costs chỉ vì báo cáo mang tên primary split.

So sánh:

~~~text
COGM split theo activities = 15.450.000
Primary presentation       = 15.450.000

Không cộng hai góc nhìn thành 30.900.000.
~~~

Primary split không tạo thêm chi phí. Nó thay cách nhìn nguồn gốc của những khoản đã nằm trong tổng.

### 12.4. Transfer structure và switching structure

Nếu structure nguồn tại activity price khác product structure, transfer structure chỉ rõ component nguồn đi vào component nhận nào. Ví dụ wages loại X và wages loại Y ở nguồn có thể cùng đi vào Wages ở product structure.

| Source structure | Source component | Receiver structure | Receiver component |
|---|---|---|---|
| CCA-EX | Wages-X | ZP01 | Wages |
| CCA-EX | Wages-Y | ZP01 | Wages |
| CCA-EX | Energy | ZP01 | Energy |
| CCA-EX | Depreciation | ZP01 | Depreciation |

Các mã là nhãn logic. Phải kiểm đủ mọi source component có giá trị, kể cả phần không nằm trong trường hợp thông thường.

SAP phân biệt transfer structure giữa hai cost component structures với switching structure trong Cost Center Accounting, vốn chuyển phân loại bên trong một structure. Không dùng hai tên thay cho nhau. [SAP – Transfer Structure for the Primary Cost Component Split](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/aba2d553088f4308e10000000a174cb4-1558.html)

### 12.5. Những lỗi đặc trưng

| Hiện tượng | Cần kiểm |
|---|---|
| Toàn bộ 3.000.000 vẫn nằm ở Máy | Có đang đọc COGM split theo activity không? Primary source có được tạo không? |
| Auxiliary split bằng 0 | Nguồn split, assignment, period/version và transfer mapping |
| Energy mất khỏi primary view | Source component có số, receiver mapping và view attributes |
| Main/auxiliary khác tổng ngoài kỳ vọng | Scope, source selection, mapping completeness, view và fixed/variable |
| Wages bị nhân đôi | Hai nguồn được cộng hai lần hoặc báo cáo cộng hai split |
| Tên primary có nhưng không có cấu trúc nguồn | Flag không thay thế dữ liệu nguồn |

## 13. Cost component views và phụ thuộc downstream

### 13.1. Hiển thị không phải price update

Một cost estimate có thể có nhiều views. Trước khi so số với material master, xác định view được dùng cho việc cập nhật và trạng thái mark/release hoặc quy trình tương ứng của môi trường.

Với P-100, policy ví dụ dùng 15.450.000 cho stock valuation. Số 15.759.000 thuộc tổng phân tích có S&A. Nếu material master hiện giá khác, trước khi sửa structure cần kiểm:

- Material, plant/valuation area và currency.
- Price unit và đơn vị đo.
- Costing validity và ngày update.
- Cost estimate/variant nào thực sự được mark/release.
- Trạng thái và logs price update.
- Stock-relevant components và rounding.
- Có thay đổi giá hoặc nguồn khác sau lần costing không.

Không release một cost estimate chỉ để chứng minh view. Thực hiện price update khi phạm vi công việc và quy trình đã cho phép.

### 13.2. COGS split cần cấu hình riêng

Cost component split trong product costing không tự tạo nhiều G/L lines cho cost of goods sold.

Trong các kịch bản hỗ trợ, COGS split sử dụng cost splitting profile, source accounts, target accounts theo cost component và assignment company code. SAP cũng nêu rằng khi posting COGS split, phạm vi cost components được dùng có điều kiện, trong đó cờ COGM có vai trò. [SAP – Splitting the Cost of Goods Sold](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/2dd0c7548342b109e10000000a423f68.html)

Do đó cần tách kết luận:

| Kết quả đã kiểm | Có thể kết luận | Chưa đủ kết luận |
|---|---|---|
| Product cost split đúng | Kết quả costing đã phân nhóm đúng trong phạm vi đã đọc | COGS journal split đúng |
| Target accounts đã cấu hình | Có mapping cấu hình | Giao dịch thực tế đã dùng đúng basis |
| Goods issue và journal đã kiểm | Giao dịch thử có kết quả theo profile | Mọi loại giao dịch khác đều được bao phủ |

Không đưa S&A vào stock hoặc COGM chỉ để làm số trên COGS account cao bằng một view khác. Phải giữ đúng policy và basis của quy trình.

### 13.3. Actual cost component split là lớp khác

Planned/standard split không tự chứng minh actual split đúng. Khi dùng Actual Costing/Material Ledger, cần kiểm activation theo valuation area, các kỳ và các kết quả close liên quan.

SAP mô tả actual cost component split cho việc nhóm actual costs qua nhiều cấp sản xuất, với cấu hình structure và activation riêng trong Actual Costing. [SAP – Actual Cost Component Split](https://help.sap.com/docs/PRODUCT_ID/56f7319a9048445eb86221af73cab72b/c7f0d353ca9f4408e10000000a174cb4.html)

Không sửa primary split của planned cost estimate để giải quyết mọi sai lệch actual. Trước hết xác định sai lệch đến từ giá thực tế, lượng thực tế, kỳ close, dữ liệu movement hay mapping.

### 13.4. Profitability và các bên dùng dữ liệu

Nếu downstream dùng component numbers hoặc groups, thay cấu trúc có thể cần thay mapping/report. Cần hỏi:

- Báo cáo dùng description hay technical component ID?
- Có transfer mapping riêng không?
- Có cộng main và auxiliary nhầm nhau không?
- Có kỳ lịch sử dùng structure cũ không?
- Có cần tách valuation view/ledger không?

Không kết luận chỉ từ báo cáo một kỳ. Một thay đổi name hoặc ID có thể ảnh hưởng so sánh qua thời gian.

## 14. Cách kiểm một cost estimate đã có

### 14.1. Ghi đầy đủ header

Trước khi xem số component, giữ material, plant, company code, costing variant, version, dates, lot size, currency, valuation view và structure dùng thực tế. Có thể thêm ledger hoặc thông số khác nếu giải pháp áp dụng.

Hai screenshots cùng material nhưng khác costing date hoặc variant không phải cùng một kết quả. Một spreadsheet thiếu lot size có thể làm unit cost trông lệch hàng trăm lần.

### 14.2. Đọc log trước kết quả

Kiểm cảnh báo và lỗi. Một cost estimate có tổng vẫn có thể có dòng chưa valuation hoặc split không đầy đủ. Không chỉ đọc traffic light tổng nếu còn thông báo cụ thể cần giải thích.

SAP có tài liệu hỗ trợ về lỗi liên quan cost component assignment, bao gồm tình huống account/cost element không được gán; transaction OKTZ được nhắc trong việc kiểm cấu hình của những môi trường phù hợp. [SAP – Cost Component Split, Support Content](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361879005.html)

Không tự kết luận mọi cảnh báo là nghiêm trọng ngang nhau. Ghi message thực tế, điều kiện gây ra, phạm vi ảnh hưởng và quyết định xử lý theo nghiệp vụ.

### 14.3. Từ itemization đến split

Với từng dòng có giá trị:

1. Xác định loại item và source object.
2. Đọc quantity, unit, price, currency và amount.
3. Xác định account/cost element và origin.
4. Xác định component nhận theo structure đang dùng.
5. Kiểm fixed/variable khi liên quan.
6. Cộng lại theo cùng view và scope.
7. Truy lower-level split nếu dòng là material có cost estimate được chuyển.

Đừng chỉ lấy tổng itemization toàn bộ views rồi so với một view split đã lọc. Cần cùng phạm vi trước khi kết luận.

### 14.4. Mẫu bảng đối chiếu

| Item | Source account | Origin | Amount | Expected component | Actual component | Kết luận |
|---|---|---|---:|---|---|---|
| RM-A | 510100 | RAW nếu dùng | 6.000.000 | 10 | Đọc từ hệ thống | So rule và source |
| PACK-B | 510200 | PACK nếu dùng | 500.000 | 20 | Đọc từ hệ thống | So rule và source |
| Labor | 910100 | Theo thiết kế | 4.000.000 | 30 | Đọc từ hệ thống | Không suy từ tên activity |
| Machine | 910200 | Theo thiết kế | 3.000.000 | 40 | Đọc từ hệ thống | Kiểm main/primary |
| Material OH | 920100 | Theo thiết kế | 600.000 | 60 | Đọc từ hệ thống | Kiểm nguồn overhead |

Bảng có cột actual để điền từ readback. Không viết PASS chỉ vì expected đã tính đúng trên giấy.

### 14.5. Khi mismatch

Tách sai lệch thành:

- **Amount**: quantity, rate, overhead, valuation hoặc currency.
- **Classification**: account/origin đi sai component.
- **View**: component không được hiển thị trong scope đang chọn.
- **Selection**: cost estimate dùng structure hoặc source khác.
- **Rollup**: lower-level split không được dùng hoặc không được giữ.
- **Presentation**: unit, subtotal, fixed/variable, main/auxiliary bị đọc nhầm.

Mỗi nhóm có hướng xử lý khác. Sửa assignment không làm rate đúng, và đổi rate không làm classification đúng.

## 15. Bộ kiểm tra có ý nghĩa trước khi bàn giao

### 15.1. Ca đơn cấp

Dùng P-100, kiểm tất cả tám components và các views được giao. Kết quả cần khớp cả amount và cách phân nhóm. Một tổng đúng không thay từng component đúng.

### 15.2. Thiếu assignment

Trong môi trường thử được phép, dùng một source account không được mapping hoặc bỏ origin của material test theo kịch bản. Kiểm hệ thống đưa ra lỗi/cảnh báo hoặc phân loại theo rule đã thiết kế. Không cho phép một fallback không có chủ đích làm lỗi biến mất.

Sau khi sửa, chạy lại cost estimate thử và giữ readback. Không dùng lại ảnh kết quả trước sửa.

### 15.3. Biên intervals và origins

Nếu rule sử dụng khoảng account, kiểm đầu, cuối và một giá trị ngoài khoảng. Nếu có origin-specific rules và rule tổng quát, kiểm từng origin, origin trống và origin ngoài danh sách theo logic thực tế.

Mục tiêu là chứng minh rule bao phủ đúng phạm vi, không chỉ chứng minh một account ở giữa interval chạy được.

### 15.4. Đa cấp

Dùng S-100 và FG-200. Kiểm retained split, total 305.000 và không cộng trùng các cấp. Nếu cơ chế costing chỉ lấy price tổng, phải giải thích vì sao khác expected và xác định thiết kế có yêu cầu split hay không.

### 15.5. Main/auxiliary và primary

Nếu dùng hai split, kiểm tổng cùng scope không bị cộng hai lần. Với primary test, kiểm 7.000.000 activity costs được phân theo nguồn và tổng COGM vẫn 15.450.000.

Nếu không có primary split trong phạm vi, ghi “không áp dụng”, không tạo thêm cấu hình để làm đủ một checklist.

### 15.6. Change và regression theo phạm vi

Khi sửa classification của bao bì, cần kiểm vật tư bao bì liên quan và một số nguồn dùng cùng account/origin rule. Khi đổi structure assignment ở company code, phạm vi rộng hơn và cần kiểm các plants/variants phụ thuộc.

Không chạy mọi quy trình trong hệ thống nếu change không liên quan. Chọn ca đủ chứng minh tác động và ghi giới hạn đã kiểm.

## 16. Ma trận expected result

| Case | Dữ liệu hoặc điều kiện | Expected |
|---|---|---|
| Header selection | P-100, plant/variant/date đã chọn | Đúng structure ZC01 theo test design |
| Raw material | 6.000.000 | Component 10 |
| Packaging | 500.000 | Component 20 |
| Activities | Labor 4.000.000, machine 3.000.000 | Components 30 và 40 |
| Overhead | 600.000 và 350.000 | Components 60 và 70 |
| COGM view | Policy ví dụ | 15.450.000 |
| Tổng có S&A | S&A 309.000 | 15.759.000 |
| Unit cost | Lot 100 EA | COGM 154.500/EA |
| Fixed/variable | Nguồn split đã cho | COGM fixed 3.250.000, variable 12.200.000 |
| Missing mapping | Source chưa được bao phủ | Kết quả ngoại lệ đúng thiết kế, không che bằng fallback |
| Multi-level | 2 S-100 và phần bổ sung FG | 305.000, giữ split |
| Primary | Activity source split đã cho | Tổng activity 7.000.000, không tăng tổng |
| Price update | Khi nằm trong scope | Basis, status và log được kiểm riêng |
| COGS split | Khi nằm trong scope | Profile, mapping và journal được kiểm riêng |
| Actual split | Khi nằm trong scope | Activation và kết quả kỳ được kiểm riêng |

Mỗi dòng cần actual result, timestamp, actor, cost estimate reference và kết luận có căn cứ. Không điền actual bằng expected.

## 17. Chẩn đoán theo triệu chứng

### 17.1. Tổng đúng nhưng bao bì mất cột

P-100 có nguyên liệu 6.500.000 và bao bì 0, trong khi COGM vẫn 15.450.000. So với expected, 500.000 đã bị chuyển từ bao bì sang nguyên liệu.

Kiểm account và origin của PACK-B trong itemization. Nếu PACK-B dùng account riêng 510200 nhưng account đó được gán component 10, sửa assignment theo thiết kế. Nếu nguyên liệu và bao bì dùng chung account, kiểm origin group và rule cho PACK.

Không đổi đơn giá bao bì xuống 0 rồi cộng một khoản vào overhead để giữ tổng. Cách đó làm sai nguồn chi phí.

### 17.2. Tổng và mọi component đều cao hơn theo tỷ lệ

Nếu tất cả số lớn hơn đúng 100 lần, kiểm lot size, price unit và đơn vị hiển thị trước khi sửa cấu hình. Nếu chỉ một activity tăng, kiểm quantity, unit conversion và rate của activity đó.

Nếu quantity nguyên liệu tăng do scrap hoặc BOM alternative, đây không phải lỗi component structure. Tách nguyên nhân tạo amount với nguyên nhân phân nhóm amount.

### 17.3. Chỉ overhead sai

Nếu nguyên liệu và activities đúng nhưng OH vật liệu là 650.000 thay vì 600.000, hệ thống có thể đang lấy cả nguyên liệu và bao bì 6.500.000 làm base 10%. Kiểm costing sheet và base selection.

Component structure có thể liên quan tới view/base trong một số thiết kế, nhưng không tự thay rate hoặc điều kiện overhead. Cần đọc đường tính thực tế. Chuyển 50.000 từ overhead sang nguyên liệu chỉ che sai lệch.

### 17.4. Itemization có số, split thiếu số

Kiểm log về assignment, structure thực dùng, account/origin và view. Nếu một component không hiện vì view loại nó, tổng cùng scope phải được xác định lại. Nếu assignment thiếu thật, phải sửa rule và cost lại theo quy trình.

Không thêm một component “khác” nhận mọi giá trị chưa map chỉ để total cân. Component dự phòng chỉ phù hợp khi có yêu cầu nghiệp vụ và rule rõ; nó không thay root cause.

### 17.5. Multi-level có tổng nhưng không có nguồn gốc

Kiểm cơ chế lấy cost của lower-level material. Có thể cost estimate đang dùng price tổng, một split cũ, một plant khác hoặc kết quả không còn hợp lệ theo ngày.

Nếu rollup flag sai, sửa theo design. Nếu source split không tồn tại, một flag ở receiver không tự tạo lại cơ cấu gốc. Cần xác định nguồn dữ liệu và chạy costing ở đúng cấp khi cần.

### 17.6. Primary không thay đổi cách nhìn

Kiểm người dùng đang mở main COGM split hay auxiliary primary split. Nếu đã đúng split, kiểm source activity price breakdown, period/version, assignment primary structure và transfer structure.

Không ép account allocation 910200 vào một primary bucket duy nhất để có hình thức “primary”. Một khoản máy gồm wages, energy và depreciation cần dữ liệu nguồn tương ứng.

### 17.7. Standard price khác cost estimate

Kiểm cùng material/plant, currency, price unit, date, selected cost estimate và trạng thái update. Standard price có thể đang phản ánh một cost estimate khác hoặc chưa được release từ kết quả đang xem.

Không chạy mark/release ngoài phạm vi chỉ để xóa chênh lệch. Phải có quyết định về cost estimate nào được sử dụng và thời điểm cập nhật theo quy trình.

### 17.8. COGS vẫn một account

Nếu costing split đúng nhưng journal COGS chỉ một source account, kiểm profile, company activation, strategy/basis, target accounts và loại giao dịch được hỗ trợ. Không đổi cost component names rồi kỳ vọng G/L tự tách.

Nếu COGS split đã posting nhưng vào default target ngoài dự kiến, kiểm target mapping và basis dùng thực tế. Một profile có default không tự chứng minh mọi component đã được cấu hình đầy đủ theo yêu cầu.

## 18. Quản trị thay đổi và lịch sử

### 18.1. Phân biệt đổi tên và đổi ý nghĩa

Đổi description cho dễ đọc có phạm vi khác đổi assignment accounts. Đổi meaning của component ID có thể ảnh hưởng mọi báo cáo lịch sử hoặc interface dùng ID đó.

Ví dụ, component 40 đang là Máy. Nếu đổi tên thành Năng lượng và dùng cùng mã để nhận toàn bộ energy, một báo cáo nhiều kỳ có thể trộn machine activity của kỳ cũ với energy của kỳ mới. Cần thiết kế thời điểm hiệu lực, structure mới hoặc cách chuyển đổi được giải pháp hỗ trợ.

### 18.2. Baseline trước thay đổi

Giữ trước sửa:

- Cấu hình source và attributes.
- Assignment tổ chức/variant.
- Một số cost estimate references và kết quả views.
- Dữ liệu itemization và split cần so.
- Reports hoặc interfaces liên quan.
- Ngoại lệ đang mở.

Sau sửa, so đúng các kết quả mới theo scope. Không coi việc old result khác new result là lỗi nếu thay đổi classification là mục tiêu; cần xem amount, component movement và tổng đã được phê duyệt.

### 18.3. Các bước kiểm soát triển khai

Một change record nên nói rõ:

~~~text
Yêu cầu: Tách bao bì khỏi nguyên liệu
Lý do: Báo cáo cần phân tích nguyên liệu và packaging riêng
Phạm vi: ZC01, các source rules đã xác định
Thay đổi: Account/origin PACK → component 20
Không thay công thức giá: quantity, rate và overhead theo baseline
Expected: 500.000 chuyển từ component 10 sang 20 trong P-100
COGM expected: giữ 15.450.000 nếu không có tác động nguồn khác
Phụ thuộc: reports, rollup, downstream mappings
Bằng chứng: config reference + new cost estimate + readback
~~~

Dòng “không thay công thức giá” trong mẫu là phạm vi của change này. Nếu change thực sự ảnh hưởng base overhead, phải mô tả lại tác động thay vì giữ kỳ vọng tổng không đổi một cách máy móc.

### 18.4. Recalculate và price update là quyết định riêng

Sau thay đổi mapping, cần cost estimate mới hoặc xử lý được hỗ trợ để xác minh kết quả theo cấu hình mới. Điều đó không tự cho phép cập nhật giá vật tư.

Price update, downstream journal và actual close có quy trình và điều kiện riêng. Bàn giao phải nói rõ đã kiểm tới bước nào. “Structure configured” và “standard price released” là hai kết quả khác nhau.

## 19. Hồ sơ bàn giao đủ để người khác kiểm lại

Một bộ hồ sơ nên bao gồm:

| Nhóm | Nội dung |
|---|---|
| Phạm vi | Deployment, release, system/client/tenant, company code, plant |
| Mục đích | Standard/simulation/inventory costing, valuation và ngày |
| Thiết kế | Component list, meanings, attributes, owners |
| Assignment | Accounts/cost elements, origins, intervals, chart |
| Selection | Organizational assignment, costing variant, main/auxiliary |
| Primary | Source structure, price split, transfer mapping nếu dùng |
| Runtime | Change/transport/deployment references |
| Input | Material, BOM/routing hoặc nguồn costing, lot size, price source |
| Result | Header, logs, itemization, split và views |
| Reconciliation | Amount, fixed/variable, multilevel và unit controls |
| Downstream | Phần price update, COGS, profitability, Actual Costing đã thử |
| Giới hạn | Các phần chưa thử, ngoại lệ và người nhận xử lý |

Một screenshot không có header có thể không biết thuộc cost estimate nào. Một bảng cấu hình không có runtime test chưa chứng minh result. Một bảng số đúng trên giấy không thay actual readback.

Ví dụ cách viết kết luận sau khi có đủ bằng chứng thực tế:

> Structure ZC01 đã được xác minh cho ngữ cảnh costing được ghi trong hồ sơ. P-100 lot 100 EA cho COGM 15.450.000, gồm các components đúng expected; tổng có S&A là 15.759.000. Fixed và variable COGM khớp 3.250.000 và 12.200.000. Ca FG-200 giữ split của S-100 và có tổng 305.000/EA. Các ngoại lệ assignment đã được xử lý và cost lại theo reference đính kèm. Phần price update và COGS split được báo riêng theo bằng chứng của từng quy trình.

Đây là mẫu kết luận, không phải thông báo một hệ thống thật đã được kiểm trong lúc đọc bài. Nếu mới có design, ghi “thiết kế dự kiến” và giữ chỗ cho actual result.

## 20. Bài tập thực hành

Tự giải trước khi đọc mục 21. Dùng đúng dữ kiện trong từng ví dụ; P-100 và FG-200 là hai bài độc lập.

### Bài 1 — Structure, split và view

Giải thích khác nhau giữa structure, split và view. Một component có full costs có tự được đưa vào stock valuation không? Main split có luôn là COGM split, auxiliary có luôn là primary split không?

### Bài 2 — Phân loại bao bì sai

P-100 cho nguyên liệu 6.500.000, bao bì 0, COGM 15.450.000. Itemization của PACK-B vẫn là 500.000 và source account đúng.

Nêu ít nhất hai nguyên nhân mapping có thể xảy ra và bằng chứng cần đọc. Có nên đổi đơn giá hoặc account determination chỉ để chuyển cột báo cáo không?

### Bài 3 — Tính P-100

Tính COGM lot, COGM/EA, S&A và tổng gồm S&A. Sau đó giả sử rate máy tăng từ 150.000/H lên 200.000/H, quantity vẫn 20 H và OH sản xuất vẫn bằng 5% nhân công + máy. Tính COGM mới và giải thích vì sao đây không chỉ là lỗi classification.

### Bài 4 — Fixed/variable và view

Một báo cáo P-100 hiển thị COGM 12.200.000. Người dùng nói hệ thống mất 3.250.000.

Cần kiểm gì trước? Dùng bảng fixed/variable để giải thích khi nào 12.200.000 là kết quả đúng. “Full costs” có nghĩa luôn cộng S&A không?

### Bài 5 — Rollup

S-100 có nguyên liệu 80.000, nhân công 20.000, máy 15.000, OH 5.000 cho 1 EA. FG-200 dùng 2 S-100 và thêm nguyên liệu 30.000, nhân công 10.000, máy 20.000, OH 5.000.

Tính split FG-200. Nếu tổng đúng 305.000 nhưng phần 240.000 S-100 chỉ nằm trong một bucket Bán thành phẩm, đã đạt yêu cầu giữ nguồn gốc chưa? Nếu export có cả subtotal FG và dòng S-100, có cộng tất cả các dòng không?

### Bài 6 — Primary split

Hoạt động nhân công 4.000.000 có wages 3.200.000 và yếu tố khác 800.000. Hoạt động máy 3.000.000 có wages 600.000, energy 900.000, depreciation 1.200.000 và yếu tố khác 300.000.

Tính bốn nhóm nguồn từ activities. Có cộng kết quả primary 7.000.000 vào activity cost 7.000.000 để tăng COGM không? Chỉ đổi tên Máy thành Khấu hao có thay được primary split không?

### Bài 7 — Chọn structure và phụ thuộc

ZC01 đã được cấu hình nhưng cost estimate vẫn dùng structure khác. Nêu các thông số cần kiểm. Sau khi product split đúng, COGS journal vẫn một account; có kết luận ZC01 sai ngay không?

### Bài 8 — Thiếu account và lịch sử

Một source account mới xuất hiện trong itemization nhưng chưa có assignment hợp lệ. Nhóm triển khai muốn gán mọi account chưa nhận diện vào component Khác.

Đánh giá cách làm. Sau khi sửa assignment, cost estimate cũ và standard price có tự đổi không? Hồ sơ bàn giao cần phân biệt những trạng thái nào?

## 21. Đáp án và giải thích

### Bài 1

Structure là quy tắc định nghĩa components, attributes và assignments. Split là kết quả số tiền của một cost estimate đã được gom theo structure. View chọn phạm vi chi phí để hiển thị hoặc sử dụng theo mục đích.

Full costs đề cập fixed cộng variable trong component theo cấu hình, không tự quyết định stock relevance. Main/auxiliary là vai trò được gán; COGM/primary là cách phân tích. Phải đọc cấu hình thực tế, không suy vai trò từ tên.

Không cộng main và auxiliary nếu đó là hai cách trình bày cùng phạm vi chi phí.

### Bài 2

Hai khả năng điển hình:

1. Account 510200 của PACK-B bị gán vào component 10 thay vì 20.
2. Nguyên liệu và bao bì dùng chung account nhưng origin PACK bị thiếu, sai hoặc rule origin-specific chưa được áp dụng.

Cần đọc header structure, itemization source account/origin, material origin nếu liên quan và assignment rule đang chạy. COGM giữ 15.450.000 chỉ cho biết total chưa đổi; classification vẫn sai 500.000.

Nếu source account và giá đã đúng, không đổi đơn giá hoặc account determination chỉ để đổi cột. Sửa đúng rule classification theo thiết kế, sau đó cost lại và đọc actual split.

### Bài 3

Kết quả ban đầu:

~~~text
COGM = 15.450.000 VND/lot 100 EA
COGM/EA = 154.500 VND
S&A = 15.450.000 × 2% = 309.000
Tổng gồm S&A = 15.759.000 VND
~~~

Khi rate máy tăng:

~~~text
Máy mới = 20 × 200.000 = 4.000.000
Tăng activity máy = 1.000.000

OH sản xuất mới = (4.000.000 nhân công + 4.000.000 máy) × 5%
                 = 400.000
Tăng OH sản xuất = 50.000

COGM mới = 15.450.000 + 1.000.000 + 50.000
          = 16.500.000 VND

COGM/EA mới = 165.000 VND
S&A mới, nếu vẫn 2% COGM = 330.000
Tổng gồm S&A mới = 16.830.000 VND
~~~

Đây là thay đổi amount do rate và overhead base. Đổi component Máy sang component khác không khôi phục được mức cost cũ. Cần phân biệt thay đổi đầu vào costing với phân loại.

### Bài 4

Kiểm view, cột fixed/variable/full, unit, lot size và cost estimate reference. Trong dữ kiện ví dụ, variable COGM đúng bằng 12.200.000 và fixed COGM bằng 3.250.000.

Nếu báo cáo đang chọn variable view, không có mất chi phí:

~~~text
12.200.000 + 3.250.000 = 15.450.000
~~~

Nếu yêu cầu là full COGM mà actual chỉ có variable, cần kiểm attributes, view và nguồn split. Full costs không tự có nghĩa gồm S&A. S&A còn phụ thuộc cost category và view.

### Bài 5

~~~text
Nguyên liệu = 2 × 80.000 + 30.000 = 190.000
Nhân công   = 2 × 20.000 + 10.000 = 50.000
Máy         = 2 × 15.000 + 20.000 = 50.000
OH          = 2 × 5.000 + 5.000   = 15.000

Tổng = 305.000 VND/EA
~~~

Nếu yêu cầu là retained split, một bucket Bán thành phẩm 240.000 không đạt dù total đúng. Cần kiểm source estimate/split, transfer/valuation source, dates, plant và rollup attributes.

Không cộng subtotal FG-200 với S-100 lần nữa. S-100 đã nằm trong tổng FG. Khi xuất dữ liệu nhiều cấp, cần đánh dấu subtotal và detail để tránh cộng trùng.

### Bài 6

~~~text
Wages        = 3.200.000 + 600.000 = 3.800.000
Energy       = 900.000
Depreciation = 1.200.000
Yếu tố khác = 800.000 + 300.000   = 1.100.000

Tổng nguồn activities = 7.000.000 VND
~~~

Không cộng thêm 7.000.000 primary vào 7.000.000 activity để tăng COGM. Hai bảng phân tích cùng một activity cost.

Đổi tên Máy thành Khấu hao không tạo dữ liệu primary split. Cần source split trong giá hoạt động và mapping/assignment đúng. Nếu source structure khác receiver, kiểm transfer structure để giữ đủ các component nguồn.

### Bài 7

Kiểm company code, plant, costing variant, date/validity, main/auxiliary assignment và valuation/ledger context nếu áp dụng. Cấu hình ZC01 tồn tại không chứng minh cost estimate đang chọn nó.

COGS journal một account chưa đủ kết luận ZC01 sai. Product cost split và COGS G/L split là hai lớp. Kiểm cost splitting profile, source/target accounts, company assignment, strategy/basis, transaction scope và journal thực tế.

### Bài 8

Một component Khác có thể có mục đích nghiệp vụ hợp lệ, nhưng không nên làm nơi che mọi account chưa được phân tích. Phải xác định nguồn account, loại chi phí, expected component, phạm vi rule và tác động.

Nếu thiếu assignment thật, ghi ngoại lệ, sửa bằng cấu hình được hỗ trợ, cost lại theo reference mới và đọc split. Không chỉ đổi một interval cực rộng rồi báo PASS.

Cost estimate đã lưu và standard price không tự được xác nhận đã đổi chỉ vì assignment được sửa. Hồ sơ phải phân biệt:

- Thiết kế được duyệt.
- Cấu hình đã triển khai.
- Cost estimate thử đã chạy và readback.
- Price update đã hoặc chưa thực hiện.
- COGS/Actual Costing/downstream đã hoặc chưa kiểm.
- Ngoại lệ còn mở và người chịu trách nhiệm.

## 22. Những câu hỏi cần trả lời trước khi xác nhận

Trước khi kết luận cost component structure đã được thiết lập hoặc kiểm tra đạt, hãy trả lời:

- Structure đang dùng thật có đúng company code, plant, variant, ngày và valuation context không?
- Mỗi source item có giá trị đã đi đúng component chưa?
- Account và origin đã đúng từ nguồn, hay mapping đang che một source account sai?
- COGM, stock valuation, fixed/variable và tổng có S&A có cùng scope khi so không?
- Lower-level split được giữ theo yêu cầu chưa?
- Primary split có nguồn và transfer mapping thật, hay chỉ có tên component?
- Main và auxiliary có đang bị cộng hai lần trong báo cáo không?
- Kết quả costing, price update, COGS journal và actual split đã được kết luận riêng theo bằng chứng chưa?
- Cấu hình mới có giữ được ý nghĩa lịch sử và các mappings downstream không?

Một cấu trúc hữu ích phải giải thích được cả tổng và thành phần. Bằng chứng tốt nối được yêu cầu nghiệp vụ tới rule, source item, cost estimate và kết quả đọc lại; tên component hoặc một tổng cân chưa đủ cho kết luận đó.
