# Nhận diện trừu tượng sai hình thành do áp dụng DRY quá sớm

Hai đoạn code có cùng bốn dòng tính giảm giá 10%. Một lập trình viên nhìn thấy sự giống nhau, trích chúng thành hàm chung **applyDiscount** và thay hai bản sao bằng hai lời gọi. Ban đầu số dòng mã giảm, nhưng vài tháng sau chính sách thành viên thay đổi, còn chiến dịch cuối tuần giữ nguyên. Hàm chung phải thêm cờ **mode**, tham số tùy chọn và nhánh rẽ riêng cho mỗi trường hợp. Mỗi lần chỉnh một chính sách, nhóm lại phải đọc và kiểm thử cả chính sách còn lại.

Đây là một ví dụ điển hình về **trừu tượng sai (wrong abstraction) hình thành do áp dụng DRY quá sớm**. Vấn đề không phải nguyên tắc DRY sai; vấn đề là người viết **đánh đồng hai đoạn code giống về hình thức với một tri thức nghiệp vụ dùng chung**. Cùng công thức hôm nay không đồng nghĩa cùng lý do thay đổi ngày mai.

Bài học thuộc chương **Mã trùng lặp (Duplicate Code)** trong học phần Code Smell. Mục tiêu là phát hiện khi một hàm chung đang tạo ra phụ thuộc không cần thiết, kiểm chứng bằng ngữ cảnh, test và lịch sử thay đổi, rồi lựa chọn **giữ hai triển khai, trích xuất quy tắc chung, hoặc tháo bỏ trừu tượng sai** một cách có kiểm soát. Cách làm này gắn với những smell khác như Long Method, Large Class, Feature Envy và Shotgun Surgery: giảm số dòng trùng lặp không có giá trị nếu làm trách nhiệm và chi phí sửa đổi trở nên khó quản lý hơn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **trùng lặp cú pháp**, **trùng lặp tri thức** và **hai nghiệp vụ hiện tình cờ giống nhau**.
2. Giải thích tại sao DRY hướng tới tránh nhiều nguồn sự thật cho **cùng một quyết định**, chứ không yêu cầu mọi đoạn mã giống chữ phải chia sẻ một hàm.
3. Nhận diện dấu hiệu trừu tượng sai: cờ chế độ, tham số tùy chọn vô nghĩa, kiểm tra nhánh theo người gọi, thay đổi chéo và tên tổng quát che giấu ý định.
4. Phân tích một tình huống cụ thể trước và sau khi trừu tượng hóa, xác định **lý do thay đổi** và **chủ sở hữu chính sách**.
5. So sánh các kỹ thuật **Extract Function**, **Inline Function**, **Move Method**, tách policy và giữ trùng lặp có chủ đích.
6. Bảo toàn hành vi bằng test và dùng dữ liệu thực tế để quyết định liệu việc chia sẻ có làm giảm chi phí bảo trì hay không.

## 2. DRY cần tránh điều gì?

**DRY — Don't Repeat Yourself** có thể hiểu là tránh để **cùng một tri thức/quy tắc có nhiều biểu diễn độc lập** mà mỗi lần thay đổi phải cập nhật đồng bộ. Khi hai nơi là hai bản sao của cùng một quy tắc, việc sửa một nơi mà quên nơi còn lại có thể gây lỗi. Đó là vấn đề đáng giải quyết.

Nhưng có ít nhất ba dạng “trùng lặp” cần phân biệt:

| Hiện tượng | Ví dụ | Câu hỏi cần hỏi |
| --- | --- | --- |
| **Trùng cú pháp** | Hai hàm cùng dùng phép nhân **10 / 100** | Chúng có thật sự biểu thị cùng một chính sách không? |
| **Trùng tri thức nghiệp vụ** | Checkout và báo cáo cùng tự định nghĩa ngưỡng miễn phí giao hàng | Ai sở hữu ngưỡng đó? Khi đổi ngưỡng, các nơi có phải đổi đồng bộ không? |
| **Trùng cấu trúc kỹ thuật** | Hai adapter đều parse JSON và chuyển lỗi từ hệ thống ngoài | Hợp đồng parse và xử lý lỗi có giống nhau không, hay chỉ giống cách viết? |

**Một nguồn sự thật** không có nghĩa một file duy nhất chứa mọi quyết định. Mỗi chính sách nên có nơi sở hữu phù hợp. Nếu **hai chính sách độc lập** cùng đang có tỷ lệ 10%, vẫn có thể có **hai nguồn sự thật khác nhau**, mỗi nguồn đúng cho một chính sách.

### 2.1. Phép thử “hai thay đổi độc lập”

Hãy thử đặt hai yêu cầu tưởng tượng:

- **Yêu cầu A:** Ban kinh doanh đổi ưu đãi thành viên Gold từ 10% thành 12%.
- **Yêu cầu B:** Nhóm marketing đổi chiến dịch cuối tuần: chỉ áp dụng từ tổng tiền 3.000 xu và làm tròn xuống.

Nếu A và B có chủ sở hữu, thời hạn, điều kiện và lịch thay đổi riêng, việc chúng cùng dùng công thức 10% trước đây **không đủ để chứng minh phải dùng chung một policy**. Ngược lại, nếu cả hai màn hình tính **cùng phí giao hàng theo một bảng giá chính thức**, việc giữ hai bộ công thức độc lập có thể là Duplicate Code cần xử lý.

### 2.2. Không nhầm tính giống nhau với sự đồng nhất

Hai dòng **formatMoney(amount)** có thể phục vụ hai hợp đồng khác nhau: một màn hình hiển thị cho người dùng và một tệp đối soát phải ghi đúng định dạng cố định. Việc gộp chỉ vì cả hai hiện dùng dấu chấm và hai chữ số thập phân có thể làm một bên bị ảnh hưởng khi bên kia thay đổi yêu cầu.

**Điểm mấu chốt:** Cùng tri thức thì nên tập trung; chỉ cùng hình thức thì **cần kiểm tra ngữ nghĩa** trước.

## 3. Trừu tượng sai là gì và thường xuất hiện thế nào?

**Trừu tượng (abstraction)** tạo một tên và hợp đồng để che giấu chi tiết chung có ý nghĩa. **Trừu tượng sai** là ranh giới gom những phần không thật sự chia sẻ cùng một trách nhiệm hoặc thay đổi theo nguyên nhân khác nhau. Nó tạo cảm giác tái sử dụng, nhưng buộc những người sử dụng khác nhau phải phụ thuộc vào cùng một khối logic.

### 3.1. Các biểu hiện dễ quan sát

1. **Hàm có quá nhiều cờ chế độ:** **isLoyalty**, **isCampaign**, **roundDown**, **skipIfCoupon**… khiến người gọi phải tự biết tổ hợp hợp lệ.
2. **Nhiều tham số tùy chọn chỉ dùng ở một nhánh:** caller A phải truyền **undefined** cho dữ liệu dành cho caller B.
3. **Hàm kiểm tra danh tính người gọi:** nếu **source === "invoice"** thì xử lý một kiểu, nếu **source === "checkout"** thì kiểu khác.
4. **Tên chung chung che nhiều hợp đồng:** **processData**, **applyRules**, **CommonDiscountEngine**, **UniversalValidator**.
5. **Một thay đổi riêng gây test vỡ ở miền khác:** sửa ưu đãi thành viên nhưng phải cập nhật kỳ vọng cho chiến dịch cuối tuần.
6. **Nhiều lời giải thích ngoại lệ:** “chính sách A giống B, ngoại trừ điều kiện X, nhưng B khác ở Y, còn Z phải bỏ qua cờ K”.
7. **Phụ thuộc vòng hoặc module dùng chung phình to:** nhiều miền nhập một package **shared** chứa kiến thức riêng của các miền còn lại.
8. **Caller phải truyền sự thật đã có trong domain:** để tính giảm giá, caller phải tự biết tỷ lệ, ngưỡng và cách làm tròn thay vì gọi chính sách sở hữu chúng.

Một hoặc hai dấu hiệu chưa đủ kết luận. Một thư viện thực sự tổng quát có thể hợp pháp có nhiều tùy chọn. Điều cần kiểm chứng là **các tùy chọn đó thuộc một hợp đồng ổn định có chủ sở hữu rõ hay chỉ là cách che các chính sách đang tách rời**.

### 3.2. Sơ đồ cách phụ thuộc có thể trở nên sai

~~~mermaid
flowchart TD
    Loyalty["Ưu đãi thành viên"] --> Shared["CommonDiscountEngine: nhiều cờ"]
    Campaign["Chiến dịch cuối tuần"] --> Shared
    Shared --> LRules["Nhánh riêng loyalty"]
    Shared --> CRules["Nhánh riêng campaign"]
    Shared --> MFlags["Các mode và tham số tùy chọn"]
~~~

Thoạt nhìn, tất cả quy tắc nằm ở một nơi. Nhưng hai luồng độc lập giờ cùng phụ thuộc vào một hàm chứa tri thức về **cả hai**. Mỗi khi thay đổi một chính sách, phải xác minh một tập nhánh chung lớn hơn. Từ góc nhìn bảo trì, có thể đây là một sự **gắn kết yếu (low cohesion)** và **phụ thuộc chéo không cần thiết (unnecessary coupling)**.

## 4. Tình huống xuyên suốt: hai chính sách cùng giảm 10%

Ta xét một ứng dụng bán hàng có hai chương trình độc lập:

- **Loyalty Gold:** giảm 10% tổng tiền hàng cho khách Gold, do nhóm quản lý chương trình thành viên quyết định.
- **Weekend Campaign:** giảm 10% tổng tiền hàng khi chiến dịch cuối tuần đang hoạt động, do nhóm marketing quyết định.

Trong ví dụ, số tiền là **số nguyên đơn vị xu**, chưa tính thuế và phí giao hàng; dữ liệu đầu vào được xác thực trước khi gọi. Ta chỉ nghiên cứu **hai phép tính độc lập**, chưa xác định liệu hai chương trình có được cộng dồn trong cùng một đơn hay không. Quy tắc cộng dồn cần được định nghĩa riêng, không được tự suy ra từ phép tính giảm giá.

### 4.1. Trạng thái ban đầu: hai hàm tương tự nhau

~~~ts
type CustomerTier = "regular" | "gold";

function calculateLoyaltyDiscountCents(
  subtotalCents: number,
  tier: CustomerTier
): number {
  return tier === "gold"
    ? Math.round(subtotalCents * 10 / 100)
    : 0;
}

function calculateWeekendDiscountCents(
  subtotalCents: number,
  campaignActive: boolean
): number {
  return campaignActive
    ? Math.round(subtotalCents * 10 / 100)
    : 0;
}
~~~

Hai hàm có biểu thức cuối khá giống nhau. Nếu chỉ dùng một công cụ dò duplicate theo dòng, có thể xuất hiện đề xuất gộp. Nhưng **điều kiện áp dụng** và **lý do thay đổi** đã khác. Hàm đầu thuộc chính sách thành viên; hàm sau thuộc một chiến dịch. Tỷ lệ bằng nhau **hôm nay** chưa phải là bằng chứng về một quy tắc chung.

**Điểm cần kiểm tra:** Liệu doanh nghiệp thực sự có một **chính sách “tất cả ưu đãi đều 10% và cùng làm tròn”** hay đây là hai quyết định độc lập tình cờ có cùng con số?

### 4.2. Tại sao bản sao chưa chắc là khoản nợ thiết kế?

Giữ hai hàm có thể có chi phí: code trùng, test tính phần trăm trùng, có thể phải sửa hai nơi nếu cùng quy tắc kỹ thuật đổi. Nhưng có một lợi ích quan trọng: mỗi chính sách **được đặt tên theo ý định**, có thể có test riêng và thay đổi mà không kéo chính sách kia theo.

Một “bản sao có chủ đích” không đồng nghĩa bỏ qua chất lượng. Hai hàm vẫn cần test và hợp đồng rõ. Nếu nhóm phát hiện hai bên dùng chung **cùng một quy tắc làm tròn được quy định chính thức**, có thể cân nhắc trích **phép toán tiền tệ thực sự chung**, nhưng không nên gộp cả điều kiện đủ điều kiện hưởng ưu đãi.

## 5. Cách áp dụng DRY quá sớm tạo ra trừu tượng sai

Giả sử nhóm vội gộp các phép tính thành một hàm và đưa thông tin của mọi chính sách vào một object:

~~~ts
type DiscountKind = "loyalty" | "weekend";

type DiscountOptions = {
  kind: DiscountKind;
  subtotalCents: number;
  tier?: CustomerTier;
  campaignActive?: boolean;
  percent: number;
  minSubtotalCents?: number;
  roundDown?: boolean;
};

function calculateSharedDiscountCents(
  options: DiscountOptions
): number {
  if (options.kind === "loyalty" && options.tier !== "gold") {
    return 0;
  }

  if (
    options.kind === "weekend" &&
    options.campaignActive !== true
  ) {
    return 0;
  }

  if (
    options.minSubtotalCents !== undefined &&
    options.subtotalCents < options.minSubtotalCents
  ) {
    return 0;
  }

  const amount = options.subtotalCents * options.percent / 100;
  return options.roundDown
    ? Math.floor(amount)
    : Math.round(amount);
}

const goldDiscount = calculateSharedDiscountCents({
  kind: "loyalty",
  subtotalCents: 3_055,
  tier: "gold",
  percent: 10
});

const weekendDiscount = calculateSharedDiscountCents({
  kind: "weekend",
  subtotalCents: 3_055,
  campaignActive: true,
  percent: 10
});
~~~

Phiên bản này có thể cho ra kết quả ban đầu giống hai hàm trước, nhưng đã đưa vào các điểm yếu thiết kế:

| Dấu hiệu | Vấn đề cụ thể |
| --- | --- |
| **kind** lựa chọn nhánh | Hàm chung hiểu rõ hai loại nghiệp vụ; thêm chương trình mới có thể buộc sửa nó |
| **tier?**, **campaignActive?** | Các tổ hợp sai như **kind=weekend** mà thiếu **campaignActive** vẫn được type cho phép |
| **percent** do caller truyền | Nơi sử dụng có thể tự đặt sai tỷ lệ; chính sách không có nguồn sở hữu rõ |
| **minSubtotalCents?** và **roundDown?** | Tham số xuất hiện để chữa khác biệt nghiệp vụ, không chứng minh chúng thuộc một hợp đồng thống nhất |
| Nhiều điều kiện theo mode | Muốn sửa một miền phải đọc, kiểm thử và review nhánh thuộc miền khác |
| Hàm có tên quá chung | **calculateSharedDiscountCents** không thể hiện chính sách giảm giá nào được áp dụng |

Đây là **ví dụ cố tình có trừu tượng sai**, không phải gợi ý cài đặt. Đặc biệt, chỉ cần caller truyền **percent: 50** thì chương trình vẫn tính 50% dù chính sách Gold có thể chỉ cho phép 10%. Khi loại chính sách và tỷ lệ bị đẩy ra ngoài, khả năng kiểm soát quyết định kinh doanh suy yếu.

### 5.1. Không phải object có tùy chọn luôn sai

Một API tính toán tổng quát có hợp đồng ổn định — chẳng hạn **roundDecimal(value, mode)** với tập mode đã được định nghĩa và có test đầy đủ — có thể cần tham số lựa chọn. Vấn đề ở ví dụ là **các cờ đại diện cho những quy tắc của các chủ thể khác nhau**, trong khi package chung không có một trách nhiệm thống nhất.

Một dấu hiệu phân biệt hữu ích: người dùng API có thể mô tả hàm chung bằng **một quy tắc nhất quán** hay chỉ bằng câu “nó làm A hoặc B hoặc C tùy cờ”?

### 5.2. Sự sai lệch không nhất thiết bộc lộ ngay

Ở giai đoạn đầu, hai lời gọi vẫn trả kết quả đúng nên test có thể đều xanh. Trừu tượng sai có thể chưa gây bug tức thì; nó tạo **rủi ro thay đổi**. Vì vậy cần kiểm chứng bằng những kịch bản thay đổi độc lập, không chỉ bằng việc so sánh output hiện tại.

## 6. Khi nghiệp vụ tách hướng, abstraction bắt đầu phình ra

Một thời gian sau, hai nhóm đưa ra yêu cầu:

1. **Loyalty Gold:** tăng tỷ lệ lên **12%**, vẫn làm tròn đến xu gần nhất.
2. **Weekend Campaign:** giữ tỷ lệ **10%**, nhưng chỉ áp dụng với subtotal từ **3.000 xu**, và **làm tròn xuống**.

Đây là **hai thay đổi chức năng riêng**, không phải refactoring. Nếu cùng tồn tại trong một hàm dùng chung, những nhánh **percent**, **minSubtotalCents**, **roundDown** có vẻ giải quyết được từng yêu cầu nhưng khiến các tham số tương tác theo nhiều tổ hợp.

Nếu sau này có thêm yêu cầu “Gold chỉ áp dụng khi không dùng coupon”, hàm chung có thể thêm **hasCoupon** và **allowStacking**, hoặc tạo thêm một mode mới. Một yêu cầu nhỏ của miền A làm API của miền B rộng thêm. Đây là biểu hiện của **sự thay đổi chéo (change coupling)**.

### 6.1. Số tổ hợp tăng nhưng không có ý nghĩa nghiệp vụ

Giả sử hàm có ba cờ boolean độc lập là **roundDown**, **hasCoupon**, **campaignActive**: về mặt kỹ thuật có tới \(2^3 = 8\) tổ hợp của ba cờ, chưa tính **kind**, tỷ lệ và ngưỡng. Không phải cả tám tổ hợp đều hợp lệ cho từng chính sách. Các tổ hợp không có nghĩa lại trở thành trạng thái mà API buộc người đọc và người kiểm thử phải cân nhắc.

**Con số tám ở đây chỉ minh họa không gian tổ hợp**, không phải khẳng định mọi dự án sẽ có tám nhánh test riêng. Một thiết kế tốt hơn nên tránh biểu diễn các trạng thái không hợp lệ hoặc không có ý nghĩa ngay trong hợp đồng.

### 6.2. Dấu hiệu trong lịch sử bảo trì

Khi mở một PR thay chính sách thành viên, reviewer phải hỏi: “Thay đổi này có ảnh hưởng chiến dịch cuối tuần không?”. Nếu có, nguy cơ nằm ở sự phụ thuộc do trừu tượng hóa; nếu không, vì sao cả hai phải chia sẻ hàm chứa quy tắc của nhau? Câu hỏi cần kiểm tra bằng diff và test thực tế, không chỉ suy đoán.

## 7. Thiết kế lại theo ý nghĩa: tách chính sách, giữ chung khi thật sự chung

Với hai lý do thay đổi độc lập, có thể khôi phục hai hàm chính sách. Trong **phiên bản sau khi yêu cầu mới đã được chấp thuận**, mỗi hàm có hợp đồng và phép tính riêng:

~~~ts
type CustomerTier = "regular" | "gold";

function assertSubtotalCents(subtotalCents: number): void {
  if (
    !Number.isSafeInteger(subtotalCents) ||
    subtotalCents < 0 ||
    subtotalCents > 1_000_000_000
  ) {
    throw new Error("INVALID_SUBTOTAL");
  }
}

function calculateLoyaltyDiscountCents(
  subtotalCents: number,
  tier: CustomerTier
): number {
  assertSubtotalCents(subtotalCents);
  if (tier !== "gold") return 0;
  return Math.round(subtotalCents * 12 / 100);
}

function calculateWeekendDiscountCents(
  subtotalCents: number,
  campaignActive: boolean
): number {
  assertSubtotalCents(subtotalCents);
  if (!campaignActive || subtotalCents < 3_000) return 0;
  return Math.floor(subtotalCents * 10 / 100);
}
~~~

Đoạn mã này là **một giai đoạn mới** so với hai hàm 10% ở phần 4, không phải thay đổi đồng thời trong cùng một file. Giới hạn subtotal từ **0 tới 1.000.000.000 xu** là một giả định kỹ thuật minh họa để số nguyên an toàn trong các phép tính hiện tại. Ứng dụng thật cần ràng buộc dựa trên hợp đồng và tiền tệ; không nên sao chép giới hạn này một cách máy móc.

Điểm quan trọng:

- Chính sách Gold và Weekend có **tên và nơi sở hữu riêng**, không truyền **kind**, **percent** hoặc **roundDown** từ caller.
- Cả hai có thể dùng chung **assertSubtotalCents** nếu **đúng cùng một hợp đồng về số tiền đầu vào**. Đây là một ví dụ chia sẻ **tri thức kỹ thuật thực sự chung**, không trộn điều kiện ưu đãi.
- Nếu một chính sách sau này nhận loại tiền hoặc điều kiện khác, việc kiểm tra đầu vào cũng cần xem lại; không nên ép cùng một hàm validator nếu yêu cầu của hai miền khác nhau.
- Tên hàm nêu rõ quyết định. Người bảo trì muốn đổi ngưỡng weekend có thể tìm đúng vị trí mà không cần hiểu nhánh thành viên.

### 7.1. Giữ nguyên phần điều phối ở nơi thích hợp

Hai hàm trên chỉ tính **hai mức giảm giả định riêng**. Nếu đơn hàng có cả điều kiện Gold và chiến dịch weekend, ứng dụng cần một **chính sách kết hợp ưu đãi** xác định liệu được cộng dồn, chọn mức lớn hơn, ưu tiên loại nào, áp thứ tự nào và giới hạn số tiền. Chính sách kết hợp không được tự xuất hiện trong một helper cộng hai mức giảm một cách ngầm định.

Ví dụ nếu nghiệp vụ công bố “chỉ lấy mức giảm lớn hơn”, thành phần sở hữu quyết định kết hợp có thể gọi cả hai hàm và chọn max. Nhưng đó là **quyết định thứ ba có tên và test riêng**; nó không chứng minh hai chính sách cơ sở phải gộp vào một hàm.

### 7.2. Sơ đồ phụ thuộc sau khi tách

~~~mermaid
flowchart TD
    L["LoyaltyPolicy"] --> LV["assertSubtotalCents: hợp đồng đầu vào"]
    C["WeekendCampaignPolicy"] --> LV
    L --> LR["Quy tắc Gold 12%"]
    C --> CR["Quy tắc weekend 10%, ngưỡng và làm tròn"]
    O["Chính sách kết hợp ưu đãi (nếu có)"] --> L
    O --> C
~~~

Phụ thuộc chung chỉ còn ở phần **đã được xác minh là chung**. Các quyết định có lý do thay đổi riêng không phải đi qua một khối điều kiện tổng hợp.

## 8. Khi nào nên trừu tượng hóa thật sự?

Không nên hiểu bài học thành “cứ có hai bản sao thì giữ nguyên”. Trùng lặp của **cùng tri thức** vẫn có thể rất tốn kém.

### 8.1. Ví dụ trùng lặp đáng gom

Giả sử cả checkout lẫn trang tóm tắt đơn hàng đều tự định nghĩa một chính sách duy nhất: “Phí giao hàng miễn khi tổng tiền hàng trước giảm từ 10.000 xu”. Nếu một nơi dùng 10.000, nơi khác đã đổi thành 12.000, người dùng nhìn thấy hai kết quả khác nhau cho cùng một quy tắc. Đây là ứng viên mạnh để tập trung chính sách:

~~~ts
function calculateShippingFeeCents(subtotalCents: number): number {
  if (!Number.isSafeInteger(subtotalCents) || subtotalCents < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }
  return subtotalCents >= 10_000 ? 0 : 500;
}
~~~

Các consumer của **cùng chính sách phí giao hàng** nên gọi vào một nguồn sở hữu (hoặc đọc kết quả đã được chốt, tùy hợp đồng). Nhưng nếu một consumer cần phí **dự tính** còn nơi khác cần phí **đã ghi trên đơn lúc đặt**, chúng có thể cần dữ liệu và vòng đời khác nhau; không nên mặc định tính lại cùng hàm ở mọi thời điểm.

### 8.2. Cùng hợp đồng, không chỉ cùng thuật toán

Một trừu tượng chung thường có lý do khi:

1. Hai nơi cùng biểu diễn **một quy tắc** được một chủ thể thay đổi.
2. Có **tập bất biến và đầu vào/đầu ra thống nhất**, không cần cờ tùy miền.
3. Khi quy tắc đổi, **mọi nơi sử dụng đều cần nhận cùng thay đổi**.
4. Tên và hợp đồng của abstraction có thể giải thích **không dựa vào tên các consumer**.
5. Phần được chia sẻ có test độc lập và không đòi kéo vào dependency của miền không liên quan.

Ví dụ, một hàm **normalizeIsoCountryCode** có thể được dùng ở nhiều nơi nếu cùng tuân một hợp đồng dữ liệu quốc gia. Nhưng một quy tắc kiểm tra **địa chỉ xuất hóa đơn** chưa chắc là một quy tắc kiểm tra **địa chỉ giao hàng**, ngay cả khi hiện cùng gọi một regex.

### 8.3. Lặp có chủ đích là một lựa chọn thiết kế

Có thể chấp nhận hai đoạn giống nhau trong giai đoạn chưa hiểu đủ sự thay đổi. Điều quan trọng là **ghi rõ lý do chúng độc lập**, đặt tên theo nghiệp vụ và có test. Đây không phải việc bỏ qua thiết kế mà là **hoãn một trừu tượng khi bằng chứng chưa đủ**.

Heuristic **“AHA” (Avoid Hasty Abstractions)** có thể hữu ích: đừng vội gộp chỉ vì thấy trùng lặp; hãy để ý các ví dụ sử dụng và hướng thay đổi trước. Đây là lời nhắc theo ngữ cảnh, **không phải quy tắc phải đợi một số bản sao cố định**.

## 9. Chọn giữa duplication và abstraction bằng một khung quyết định

Hãy xem một thay đổi cụ thể và hỏi:

| Câu hỏi | Nghiêng về giữ tách biệt | Nghiêng về dùng chung |
| --- | --- | --- |
| Ai quyết định thay đổi? | Hai nhóm/nguồn yêu cầu độc lập | Cùng một chính sách hoặc cùng một chủ thể |
| Kỳ vọng khi A đổi | B phải giữ nguyên | B phải cập nhật cùng |
| Hợp đồng đầu vào/đầu ra | Khác điều kiện, lỗi, làm tròn, dữ liệu hợp lệ | Một hợp đồng có thể mô tả rõ cho mọi caller |
| Tên chung có ý nghĩa không? | Chỉ gọi được là **processCommon** hoặc cần mode | Có tên nghiệp vụ hoặc thuật toán thực sự chung |
| Lịch sử thay đổi | A/B thường thay đổi vì lý do riêng, nhiều nhánh ngoại lệ | Cùng sửa do một yêu cầu và từng có lỗi lệch quy tắc |
| Chi phí test | Dùng chung khiến phải xét nhiều tổ hợp cờ | Dùng chung loại bỏ test và code kiểm tra trùng cùng hợp đồng |
| Phụ thuộc module | Hai miền bị kéo vào shared module chứa tri thức của nhau | Một module sở hữu chính sách được nhiều consumer sử dụng |

Không cần mọi ô cùng hướng mới được quyết định. Chẳng hạn hai adapter có thể cùng dùng một thư viện parse JSON chuẩn dù mỗi adapter có schema riêng. Điều phải tránh là **phần chung bắt đầu quyết định nội quy riêng của từng adapter**.

### 9.1. Một dạng tính toán chi phí để suy nghĩ, không phải công thức tuyệt đối

Có thể hình dung:

\[
\text{Chi phí bảo trì} \approx
\text{chi phí tìm hiểu}
+ \text{chi phí sửa}
+ \text{chi phí kiểm thử}
+ \text{chi phí lỗi hồi quy}.
\]

Với duplication của **cùng quy tắc**, chi phí tăng vì phải đồng bộ nhiều bản sao. Với **trừu tượng sai**, chi phí tăng vì phải hiểu nhiều nhánh, phối hợp nhiều owner và test các consumer không liên quan. Phép tính chỉ hỗ trợ đặt câu hỏi; **không có cách suy ra chất lượng thiết kế chỉ từ số dòng hoặc số hàm**.

## 10. Test để tách refactoring khỏi thay đổi chính sách

### 10.1. Test đặc trưng cho mỗi chính sách

Đối với phiên bản sau thay đổi ở phần 7, các test đơn giản có thể kiểm chứng hai yêu cầu khác nhau:

~~~ts
import assert from "node:assert/strict";

assert.equal(calculateLoyaltyDiscountCents(3_055, "gold"), 367);
assert.equal(calculateLoyaltyDiscountCents(3_055, "regular"), 0);
assert.equal(calculateLoyaltyDiscountCents(2_500, "gold"), 300);

assert.equal(calculateWeekendDiscountCents(2_999, true), 0);
assert.equal(calculateWeekendDiscountCents(3_055, true), 305);
assert.equal(calculateWeekendDiscountCents(3_055, false), 0);

assert.throws(
  () => calculateLoyaltyDiscountCents(-1, "gold"),
  /INVALID_SUBTOTAL/
);
~~~

Ở subtotal **3.055 xu**, Gold giảm **367 xu** sau khi làm tròn 12%, còn weekend giảm **305 xu** sau khi làm tròn xuống 10%. Đây là hai kỳ vọng khác nhau và được kiểm thử độc lập. Với subtotal **2.999 xu**, weekend không áp dụng dù chiến dịch đang hoạt động.

Những test này chỉ minh họa vài trường hợp; với sản phẩm thật phải xem điều kiện biên, hợp đồng tiền tệ, giới hạn giá trị và chính sách cộng dồn. Test của một chính sách **không nên buộc biết chi tiết mode/cờ nội bộ của chính sách khác**.

### 10.2. Test trừu tượng hóa mà không đổi hành vi

Giả sử muốn **gỡ hàm chung** và quay về hai policy vì phần chung đã phình to. Đây có thể là refactoring thuần nếu giữ nguyên kết quả của mỗi caller tại thời điểm hiện tại:

1. Thu thập **characterization test** cho từng caller đang dùng hàm chung.
2. Liệt kê các tổ hợp tham số mà caller thực sự sử dụng, kể cả lỗi và điều kiện biên.
3. Tạo các hàm policy riêng **với cùng hành vi hiện hành**, chuyển từng caller, chạy test.
4. Chỉ xóa hàm chung sau khi không còn người dùng và đã kiểm tra tương thích.
5. Nếu muốn đổi Gold từ 10% sang 12% hoặc thêm ngưỡng weekend, thực hiện như **thay đổi nghiệp vụ riêng** với test kỳ vọng mới.

Không được lấy việc đổi cấu trúc làm lý do “sửa luôn” cách làm tròn, ngưỡng hoặc thứ tự áp ưu đãi mà không xác nhận yêu cầu.

### 10.3. Test tại ranh giới tích hợp

Nếu hàm chung đang được gọi từ các module khác, test unit xanh chưa chắc đã đủ. Cần kiểm tra:

- Các consumer còn gọi đúng chính sách theo tên và chữ ký mới không?
- Có thay đổi dữ liệu JSON, API, schema, tên event hay phiên bản package công khai không?
- Bên gọi có đang truyền **percent**, **mode** hoặc enum cũ từ cấu hình không?
- Có thao tác lưu trữ hoặc cache dựa vào giá trị của abstraction cũ không?
- Có trường hợp rollback hoặc retry làm gọi lại chính sách và tính khác đi không?

Nếu refactoring làm thay đổi API công khai, phải có chiến lược compatibility; **không nên coi mọi thao tác đổi tên hay đổi tham số là hoàn toàn nội bộ**.

## 11. Tháo bỏ trừu tượng sai một cách có kiểm soát

Khi có bằng chứng rằng abstraction đang gộp nhiều chính sách độc lập, một quy trình an toàn:

### Bước 1. Xác định các consumer và trách nhiệm

Liệt kê caller hiện tại, ai sở hữu nghiệp vụ của từng caller, các tham số đang truyền và những quy tắc mà caller thực sự cần. Không tự đọc “ý định” chỉ từ tên mode; phải xem yêu cầu, test và code thực thi.

### Bước 2. Khôi phục hợp đồng riêng cho từng quyết định

Thay vì một **calculateSharedDiscountCents** với nhiều tham số, xác định các API theo tên **calculateLoyaltyDiscountCents** và **calculateWeekendDiscountCents**. Các API riêng nên nhận **những dữ liệu liên quan**, không bắt caller truyền tùy chọn dành cho nghiệp vụ khác.

### Bước 3. Giữ hành vi hiện tại qua một lớp chuyển đổi khi cần

Nếu có nhiều caller chưa thể thay đổi cùng lúc, có thể để lại một adapter cũ gọi sang các policy mới theo mode. Adapter này là **lớp tương thích có thời hạn**, không phải nơi tiếp tục thêm quy tắc nghiệp vụ. Phải kiểm tra khi nào consumer đã được chuyển hết.

### Bước 4. Chuyển từng caller và chạy test

Di chuyển từng luồng, kiểm tra kết quả và hành vi lỗi. Với những lời gọi đang truyền tham số không hợp lệ hoặc thiếu tham số, cần xác định rõ hành vi cũ trước khi thay bằng ngoại lệ mới. Không tự đổi hợp đồng trong một PR được ghi nhãn refactor.

### Bước 5. Xóa phần chung không còn thực sự chung

Khi các caller đã chuyển và không còn phụ thuộc công khai, **Inline Function** hoặc bỏ hàm tổng quát cũ có thể giúp giảm tầng chuyển tiếp. Giữ lại những thành phần thật sự chung như phép kiểm tra giá trị xu nếu hợp đồng của các policy hoàn toàn giống nhau.

### Bước 6. Đọc lại hướng phụ thuộc và lịch sử sửa

Kiểm tra việc sửa chính sách Gold có còn buộc đọc, chạm hoặc chạy nhánh đặc biệt của weekend không. Nếu một thay đổi vẫn lan qua nhiều module không liên quan, cần điều tra thêm nơi **sở hữu quyết định**, chứ không chỉ số lượng helper.

### 11.1. Không phải lúc nào cũng cần tách hẳn

Đôi khi abstraction ban đầu sai vì thiếu một **khái niệm thật** chứ không vì mọi thứ phải độc lập. Ví dụ các loại giảm giá thực sự cùng tuân một **DiscountRule** ổn định với điều kiện và cách áp dụng do một engine thống nhất quản lý. Khi đó có thể dùng polymorphism, strategy hoặc dữ liệu chính sách phù hợp, miễn rằng:

- Mỗi quy tắc mô tả được bằng hợp đồng rõ ràng.
- Các trạng thái không hợp lệ được kiểm soát.
- Việc thêm policy không buộc sửa tràn lan mọi policy khác.
- Engine không phải biết quá nhiều chi tiết của từng chủ thể nghiệp vụ.

Không nên đổi một hàm nhiều cờ thành **nhiều lớp một phương thức** chỉ để làm code nhìn có vẻ hướng đối tượng hơn. Chi phí số loại, dependency và điều hướng cũng cần cân nhắc.

## 12. Kiểm chứng bằng lịch sử thay đổi, chỉ số và phản hồi người sửa

Số đoạn trùng hoặc phần trăm duplication có ích để ưu tiên xem xét, nhưng không đủ để kết luận. Nên phối hợp các loại bằng chứng:

| Tín hiệu/đo lường | Nó có thể cho biết gì? | Giới hạn cần lưu ý |
| --- | --- | --- |
| Số khối mã giống nhau | Có những vùng nên kiểm tra Duplication | Giống cú pháp không bảo đảm cùng ý nghĩa |
| Cùng sửa trong PR/commit | Nhiều nơi có thể đang chịu một yêu cầu chung | Một PR có thể chứa nhiều lý do độc lập |
| Số cờ và tham số tùy chọn | API chung có nhiều chế độ và trạng thái không hợp lệ không? | Một thư viện tổng quát thật có thể cần cấu hình |
| Số nhánh theo source/mode | Hàm chung có hiểu quá nhiều về caller không? | Một dispatcher rõ trách nhiệm có thể hợp lý |
| Số test phải chỉnh khi một policy đổi | Có sự thay đổi chéo không cần thiết không? | Test integration toàn luồng có thể phải đổi hợp lệ |
| Số lần lỗi do lệch quy tắc | Trùng tri thức có gây lỗi khi sửa thiếu không? | Lỗi có thể bắt nguồn từ hiểu sai yêu cầu |
| Công đọc hiểu và review | Người sửa có xác định được nguồn sở hữu chính sách không? | Phụ thuộc độ quen codebase và công cụ |

### 12.1. Kịch bản đánh giá minh họa

Hãy chọn một yêu cầu như “Thay mức Gold từ 10% sang 12%, giữ weekend không đổi”, rồi theo dõi:

- Phải mở những nơi nào để biết công thức được định nghĩa ở đâu?
- Phải sửa những file nào vì **cùng một lý do**?
- Có bị buộc thay đổi tham số mode hoặc thêm nhánh weekend không?
- Test nào chứng minh weekend không đổi? Test nào chứng minh Gold đã đổi?
- Sau khi áp dụng, xuất hiện lỗi do coupling hay do thiếu kiểm chứng không?

Ví dụ một nhóm đo được trước khi sửa abstraction mất 90 phút để phân tích nhánh chung và sau khi tách còn 35 phút. Đó chỉ là **kịch bản minh họa**, không phải kết quả khảo sát. Phải quan sát một tập thay đổi đại diện trước khi quy kết việc tách chính sách luôn tiết kiệm thời gian.

## 13. Quan hệ với các code smell khác

| Code smell | Trừu tượng sai có thể tạo hoặc che giấu vấn đề gì? | Câu hỏi kiểm chứng |
| --- | --- | --- |
| **Duplicate Code** | Cố loại bỏ mọi bản sao có thể gộp nhầm hai quy tắc độc lập | Các bản sao có phải cùng nguồn tri thức và thay đổi đồng bộ không? |
| **Long Method** | Hàm chung thêm nhiều nhánh mode, điều kiện và xử lý ngoại lệ | Có đang chứa nhiều chính sách đáng tách riêng không? |
| **Large Class** | **CommonService** hoặc **DiscountManager** tích lũy ngày càng nhiều trách nhiệm | Các method/field có cùng lý do thay đổi không? |
| **Feature Envy** | Helper chung đọc sâu dữ liệu các domain khác nhau để tự quyết định | Hành vi có nên thuộc policy/đối tượng sở hữu dữ liệu không? |
| **Shotgun Surgery** | Một thay đổi vào abstraction buộc cập nhật nhiều caller/cấu hình; hoặc duplication thật khiến sửa nhiều bản sao | Nguồn quyết định có bị phân tán, hay dependency không cần thiết khiến đổi lan rộng? |

Những mối quan hệ trên là **giả thuyết**, không phải chuỗi nhân quả tự động. Ví dụ, một hàm có nhiều nhánh vẫn có thể là **state machine** có trách nhiệm hợp lý. Điều quan trọng là phân biệt các nhánh cùng một vòng đời nghiệp vụ với các nhánh chỉ tồn tại vì cố gộp những miền riêng.

### 13.1. Tên rõ ràng không cứu được abstraction sai

Đổi **CommonDiscountEngine** thành **FlexibleDiscountPolicyProcessor** không làm biến mất sự phụ thuộc giữa loyalty và weekend. Vấn đề nằm ở **ai quyết định điều kiện, tỷ lệ và cách làm tròn**, không nằm ở số lượng từ trong tên.

### 13.2. Tránh chuyển nợ thiết kế sang nơi khác

Nếu sau khi tách policy, mỗi caller vẫn tự tính **percent**, tự quyết định ngưỡng và tự làm tròn, ta mới chỉ chuyển duplication sang caller. Một ranh giới có ích khi **nguồn ra quyết định** nằm ở nơi có trách nhiệm, còn các consumer nhận kết quả theo hợp đồng rõ ràng.

## 14. Các hiểu lầm thường gặp

**“Hai đoạn giống nhau thì vi phạm DRY.”** Không hẳn. Nếu chúng diễn đạt hai tri thức độc lập, đó chỉ là trùng cú pháp. DRY trở thành vấn đề khi cùng một tri thức phải sửa đồng bộ ở nhiều nơi.

**“Đợi đủ ba bản sao rồi mới trích xuất.”** Không có con số phổ quát. Hai bản sao của cùng quy tắc quan trọng có thể cần gom ngay; năm đoạn trông giống nhau nhưng thuộc năm chính sách độc lập có thể nên để riêng.

**“Đã có helper dùng chung thì ít bảo trì hơn.”** Chưa chắc. Helper chứa nhiều mode có thể tăng phụ thuộc và số trường hợp phải kiểm thử; lớp wrapper không có hợp đồng chỉ thêm bước điều hướng.

**“Có nhiều cờ thì chỉ cần dùng Strategy Pattern.”** Strategy có thể hợp lý khi đó là một họ thuật toán thực sự chung. Nếu các chính sách không chia sẻ một trách nhiệm, đổi từ **if** sang nhiều class vẫn giữ nguyên coupling khái niệm.

**“Giữ hai bản sao là không chịu cải thiện chất lượng.”** Giữ duplication có chủ đích, có test và lý do tách biệt là một lựa chọn. Điều cần cải thiện là trách nhiệm mơ hồ, sai quy tắc và khó thay đổi.

**“Mọi utility kỹ thuật đều nên được copy thay vì chia sẻ.”** Không đúng. Những tiện ích có hợp đồng thực sự chung như kiểm tra số nguyên an toàn, parse chuẩn được thống nhất hay mã hóa dữ liệu có thể đáng dùng chung. Sự khác biệt là **chúng không tự quyết định chính sách của từng miền**.

## 15. Bài tập phân tích và gợi ý giải

### Bài 1. Hai bản sao giống nhau có nên gộp?

Hệ thống có hai hàm:

~~~ts
function calculateMemberGiftCents(totalCents: number): number {
  return Math.floor(totalCents * 5 / 100);
}

function calculatePartnerCommissionCents(totalCents: number): number {
  return Math.floor(totalCents * 5 / 100);
}
~~~

**Câu hỏi:** Có nên tạo **calculateFivePercent(total)** dùng chung?

**Gợi ý:** Chưa có đủ bằng chứng. Quà tặng thành viên và hoa hồng đối tác có **chủ thể quyết định** và **lý do thay đổi** khác nhau. Hai phép tính tình cờ cùng 5% không có nghĩa chúng là cùng một chính sách. Có thể giữ hai hàm và test riêng. Nếu có một quy tắc kỹ thuật chung về phân bổ số tiền và làm tròn áp dụng cho cả hai, hãy xem liệu phần **được xác nhận là chung** có đáng trích xuất không.

### Bài 2. Khi nào nên dùng chung?

Checkout và trang quản trị cùng tự kiểm tra ngưỡng miễn phí giao hàng là **10.000 xu**. Một yêu cầu nâng ngưỡng lên **12.000 xu** khiến checkout đã đổi nhưng trang quản trị chưa đổi.

**Gợi ý:** Đây là bằng chứng của **cùng một tri thức được định nghĩa ở nhiều nơi**, nếu cả hai đang diễn đạt **một chính sách phí giao hàng hiện hành**. Nên tập trung nguồn quyết định hoặc dùng kết quả đã ghi nhận theo hợp đồng. Cần phân biệt phí hiện tại với phí lịch sử của đơn đã tạo, tránh tính lại sai.

### Bài 3. Phát hiện dấu hiệu trừu tượng sai

~~~ts
function formatDocument(
  data: unknown,
  isInvoice: boolean,
  includeTax: boolean,
  hasDeliveryAddress: boolean,
  useLegacyTemplate: boolean
): string {
  // Nhiều nhánh dựa trên loại tài liệu và tùy chọn.
  return "";
}
~~~

**Câu hỏi:** Các cờ có chứng minh phải tách hàm không?

**Gợi ý:** Chưa. Cần tìm xem đây là một **formatter theo hợp đồng chung** với cấu hình hợp lệ hay đang gộp cách tạo **hóa đơn và phiếu giao hàng** vốn có yêu cầu và lịch thay đổi khác nhau. Kiểm tra bộ test, caller, ý nghĩa từng cờ, trạng thái bất hợp lệ và lịch sử PR. Nếu hai loại tài liệu có trách nhiệm độc lập, có thể tách formatter theo loại; nếu cùng pipeline nhưng khác cấu hình hợp lệ, cần mô hình lựa chọn rõ hơn và giới hạn tổ hợp sai.

### Bài 4. Gỡ abstraction mà không làm đổi nghiệp vụ

Hàm chung hiện được gọi từ ba nơi, trong đó hai nơi áp dụng làm tròn gần nhất và một nơi luôn làm tròn xuống. Nhóm muốn tách chính sách cho từng caller.

**Gợi ý:** Viết characterization test cho kết quả hiện tại ở cả ba consumer; phân loại các tham số đang thực sự dùng; tạo API riêng trả đúng kết quả; chuyển từng caller, giữ compatibility nếu có consumer ngoài; kiểm tra test sau mỗi bước. Không thay đổi tỷ lệ hoặc cách làm tròn cùng lúc với refactoring.

### Bài 5. Thiết kế test bảo vệ sự độc lập

Yêu cầu mới: Gold tăng từ 10% lên 12%; weekend vẫn 10%, chỉ áp dụng từ 3.000 xu và làm tròn xuống. Với subtotal **3.055 xu**, kết quả giảm giá là bao nhiêu?

**Gợi ý:** Gold giảm **367 xu** (12% làm tròn gần nhất); weekend giảm **305 xu** (10% làm tròn xuống). Nên có test cho **hai chính sách riêng**, giá trị dưới ngưỡng và không đủ điều kiện. Một lỗi ở policy Gold không được làm thay đổi kỳ vọng của policy weekend.

### Bài 6. Khi một shared module trở nên quá lớn

Nhóm có package **shared-business-utils** chứa hàm tính hoa hồng, xử lý hoàn tiền, định dạng nhãn giao hàng và kiểm tra hạn sử dụng voucher. Mỗi tính năng thêm lại bổ sung một tham số **source** hoặc một helper mới.

**Gợi ý:** Tìm chủ sở hữu của từng quyết định; đánh giá cohesion và các nơi cùng thay đổi. Có thể đưa quy tắc trở về các module nghiệp vụ thích hợp, giữ lại các thuật toán kỹ thuật thật sự chung. Không bắt buộc phải chia thành nhiều package nếu hệ thống nhỏ, nhưng cần đặt ranh giới để một thay đổi **hoàn tiền** không buộc cả **giao hàng** hoặc **voucher** thay đổi vô cớ.

## 16. Tổng kết

**DRY không phải cuộc thi xóa càng nhiều dòng giống nhau càng tốt.** Trùng lặp đáng xử lý khi **cùng một tri thức hoặc quy tắc nghiệp vụ** được duy trì ở nhiều nơi và có nguy cơ lệch nhau. Hai đoạn giống cú pháp nhưng có **lý do thay đổi độc lập** có thể nên giữ riêng.

Trừu tượng sai do áp dụng DRY quá sớm thường lộ qua **mode, cờ, tham số tùy chọn theo caller, điều kiện ngoại lệ, test ảnh hưởng chéo và trách nhiệm thiếu chủ sở hữu**. Hãy kiểm chứng bằng yêu cầu thực, lịch sử thay đổi, luồng phụ thuộc và test; sau đó chọn giữ duplication có chủ đích, **Extract Function** phần thật sự chung, **Inline Function** để tháo lớp trung gian sai, hoặc tách policy thành các ranh giới đúng nghĩa. Thành công không phải là ít dòng hơn, mà là **một thay đổi chỉ tác động đến đúng quyết định cần thay đổi, với hành vi dễ hiểu và được kiểm thử an toàn**.
